from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.catalog.contracts import (
    AdminCatalog,
    CategoryCreate,
    CategoryUpdate,
    CategoryView,
    PublicCatalog,
    PublishedTemplate,
    Revision,
    Slug,
    TemplateContent,
    TemplateCreate,
    TemplateUpdate,
    TemplateView,
    VersionPage,
    VersionView,
)
from app.catalog.models import Category, Template, TemplateVersion

router = APIRouter(prefix="/api", tags=["catalog"])
Actor = Annotated[AccountView, Depends(current_account)]


def category_view(row: Category) -> CategoryView:
    return CategoryView.model_validate(row, from_attributes=True)


def template_view(row: Template) -> TemplateView:
    return TemplateView(
        id=row.id,
        category_id=row.category_id,
        content=TemplateContent.model_validate(row.draft),
        revision=row.revision,
        published_version=row.published_version,
        latest_version=row.latest_version,
    )


async def locked_template(db: AsyncSession, template_id: str, revision: int) -> Template:
    row = await db.scalar(select(Template).where(Template.id == template_id).with_for_update())
    if row is None:
        raise HTTPException(404, "Template not found")
    if row.revision != revision:
        raise HTTPException(409, "Stale revision")
    return row


@router.get("/catalog")
async def public_catalog(response: Response) -> PublicCatalog:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        rows = (
            await db.execute(
                select(Category, Template, TemplateVersion)
                .join(Template, Template.category_id == Category.id)
                .join(
                    TemplateVersion,
                    (TemplateVersion.template_id == Template.id)
                    & (TemplateVersion.version == Template.published_version),
                )
                .where(Category.enabled)
                .order_by(Category.sort_order, Category.id, Template.id)
            )
        ).all()
        categories: dict[str, CategoryView] = {}
        templates: list[PublishedTemplate] = []
        for category, template, version in rows:
            categories[category.id] = category_view(category)
            templates.append(
                PublishedTemplate(
                    id=template.id,
                    category_id=category.id,
                    version=version.version,
                    content=TemplateContent.model_validate(version.content),
                )
            )
        return PublicCatalog(categories=list(categories.values()), templates=templates)


@router.get("/admin/catalog")
async def admin_catalog(_: Actor) -> AdminCatalog:
    async with sessions() as db:
        categories = await db.scalars(select(Category).order_by(Category.sort_order, Category.id))
        templates = await db.scalars(select(Template).order_by(Template.category_id, Template.id))
        return AdminCatalog(
            categories=[category_view(row) for row in categories],
            templates=[template_view(row) for row in templates],
        )


@router.post("/admin/catalog/categories", status_code=201, dependencies=[Depends(same_origin)])
async def create_category(payload: CategoryCreate, actor: Actor) -> CategoryView:
    try:
        async with sessions() as db, db.begin():
            await verify_actor(db, actor)
            if (await db.scalar(select(func.count()).select_from(Category)) or 0) >= 100:
                raise HTTPException(409, "Category limit reached")
            row = Category(**payload.model_dump(), revision=1)
            db.add(row)
            await db.flush()
            record(db, actor, "category.created", row.id)
            return category_view(row)
    except IntegrityError as exc:
        raise HTTPException(409, "Category already exists") from exc


@router.put("/admin/catalog/categories/{category_id}", dependencies=[Depends(same_origin)])
async def update_category(category_id: Slug, payload: CategoryUpdate, actor: Actor) -> CategoryView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(select(Category).where(Category.id == category_id).with_for_update())
        if row is None:
            raise HTTPException(404, "Category not found")
        if row.revision != payload.revision:
            raise HTTPException(409, "Stale revision")
        row.label, row.description, row.icon = payload.label, payload.description, payload.icon
        row.enabled, row.sort_order = payload.enabled, payload.sort_order
        row.revision += 1
        record(db, actor, "category.updated", row.id, f"revision={row.revision}")
        return category_view(row)


@router.post("/admin/catalog/templates", status_code=201, dependencies=[Depends(same_origin)])
async def create_template(payload: TemplateCreate, actor: Actor) -> TemplateView:
    try:
        async with sessions() as db, db.begin():
            await verify_actor(db, actor)
            if await db.get(Category, payload.category_id) is None:
                raise HTTPException(404, "Category not found")
            if (await db.scalar(select(func.count()).select_from(Template)) or 0) >= 500:
                raise HTTPException(409, "Template limit reached")
            row = Template(
                id=payload.id,
                category_id=payload.category_id,
                draft=payload.content.model_dump(mode="json"),
                revision=1,
                published_version=None,
                latest_version=0,
            )
            db.add(row)
            await db.flush()
            record(db, actor, "template.created", row.id)
            return template_view(row)
    except IntegrityError as exc:
        raise HTTPException(409, "Template already exists") from exc


@router.put("/admin/catalog/templates/{template_id}", dependencies=[Depends(same_origin)])
async def update_template(template_id: Slug, payload: TemplateUpdate, actor: Actor) -> TemplateView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await locked_template(db, template_id, payload.revision)
        row.draft = payload.content.model_dump(mode="json")
        row.revision += 1
        record(db, actor, "template.updated", row.id, f"revision={row.revision}")
        return template_view(row)


@router.post("/admin/catalog/templates/{template_id}/publish", dependencies=[Depends(same_origin)])
async def publish(template_id: Slug, payload: Revision, actor: Actor) -> TemplateView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await locked_template(db, template_id, payload.revision)
        content = TemplateContent.model_validate(row.draft)
        row.latest_version += 1
        row.published_version = row.latest_version
        row.revision += 1
        db.add(
            TemplateVersion(
                template_id=row.id,
                version=row.latest_version,
                content=content.model_dump(mode="json"),
                created_at=datetime.now(UTC),
            )
        )
        record(db, actor, "template.published", row.id, f"version={row.latest_version}")
        return template_view(row)


@router.post(
    "/admin/catalog/templates/{template_id}/unpublish", dependencies=[Depends(same_origin)]
)
async def unpublish(template_id: Slug, payload: Revision, actor: Actor) -> TemplateView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await locked_template(db, template_id, payload.revision)
        row.published_version = None
        row.revision += 1
        record(db, actor, "template.unpublished", row.id)
        return template_view(row)


@router.get("/admin/catalog/templates/{template_id}/versions")
async def versions(
    template_id: Slug,
    _: Actor,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    include_total: bool = False,
) -> list[VersionView] | VersionPage:
    query = select(TemplateVersion).where(TemplateVersion.template_id == template_id)
    async with sessions() as db:
        if await db.get(Template, template_id) is None:
            raise HTTPException(404, "Template not found")
        rows = await db.scalars(
            query.order_by(TemplateVersion.version.desc()).limit(limit).offset(offset)
        )
        items = [
            VersionView(version=row.version, content=TemplateContent.model_validate(row.content))
            for row in rows
        ]
        if not include_total:
            return items
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        return VersionPage(items=items, total=total)
