from datetime import UTC, datetime
from pathlib import Path as FilePath
from typing import Annotated
from uuid import UUID, uuid4, uuid5

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.catalog.contracts import Revision, theme_allowed
from app.catalog.models import Category, Template, TemplateVersion
from app.config import settings
from app.identity.models import Creator
from app.identity.router import CreatorView, me
from app.identity.telegram_notifications import enqueue
from app.invitations.access import (
    configure_opening,
    opening_of,
    require_access,
    set_grant,
    start_timer,
    status,
    verify_pin,
)
from app.invitations.attachments import configure_attachments, ids, views, views_for
from app.invitations.contracts import (
    GIFT_CATEGORIES,
    AccessStatus,
    AdminInvitation,
    AdminInvitationPage,
    AttachmentSettings,
    InvitationContent,
    InvitationCreate,
    InvitationPersonalization,
    InvitationUpdate,
    InvitationView,
    MediaView,
    MeetingAgreement,
    PublicInvitation,
    RecipientReply,
    ScenarioCustomization,
    Snapshot,
    Status,
    UnlockRequest,
)
from app.invitations.models import Invitation
from app.media.models import MediaAsset
from app.payments.addons import consume_credit, payment_summaries
from app.payments.service import guard_mutation

router = APIRouter(prefix="/api", tags=["invitations"])
Owner = Annotated[CreatorView, Depends(me)]
Admin = Annotated[AccountView, Depends(current_account)]
Token = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{43}$")]


def validate_content(content: InvitationPersonalization, snapshot: Snapshot) -> None:
    if not theme_allowed(content.theme, snapshot.template.themes):
        raise HTTPException(422, "Theme unavailable")
    if "background" in content.model_fields_set and not snapshot.template.background.allows(
        content.background
    ):
        raise HTTPException(422, "Background unavailable")
    gift = content.scenario.gift
    if gift and (
        snapshot.template.mode != "greeting"
        or gift.kind != GIFT_CATEGORIES.get(snapshot.category_id)
    ):
        raise HTTPException(422, "Gift scenario unavailable for this template")


async def validate_scenario_media(
    db: AsyncSession, row: Invitation, scenario: ScenarioCustomization
) -> None:
    photos = [
        *scenario.photos.values(),
        *(page.photo_id for page in scenario.pages if page.photo_id is not None),
    ]
    if not photos and not scenario.media_layout:
        return
    attached = {item.id: item.kind for item in await views(db, row)}
    if any(attached.get(item) != "image" for item in photos):
        raise HTTPException(422, "Scenario photos must be attached images")
    for item, placement in scenario.media_layout.items():
        if item not in attached:
            raise HTTPException(422, "Media layout requires attached files")
        if placement == "background" and attached[item] == "audio":
            raise HTTPException(422, "Audio cannot be used as a background")
    if sum(placement == "background" for placement in scenario.media_layout.values()) > 1:
        raise HTTPException(422, "Only one background attachment is supported")


def build_view(
    row: Invitation, attachments: list[MediaView], summary: tuple[int, bool]
) -> InvitationView:
    return InvitationView(
        edit_credits=summary[0] if row.status == "published" else 0,
        pending_payment=summary[1],
        id=row.id,
        template_id=row.template_id,
        template_version=row.template_version,
        snapshot=Snapshot.model_validate(row.snapshot),
        content=InvitationContent.model_validate(row.content),
        attachments=attachments,
        status=TypeAdapter(Status).validate_python(row.status),
        token=row.token,
        opens_at=row.opens_at,
        pin_enabled=row.pin_hash is not None,
        expires_at=row.expires_at,
        revision=row.revision,
        created_at=row.created_at,
        opened_at=row.opened_at,
        response=RecipientReply.model_validate(row.response) if row.response else None,
        responded_at=row.responded_at,
        meeting_agreement=MeetingAgreement.model_validate(row.meeting_agreement)
        if row.meeting_agreement
        else None,
    )


async def invitation_views(db: AsyncSession, rows: list[Invitation]) -> list[InvitationView]:
    if not rows:
        return []
    invitation_ids = [row.id for row in rows]
    attachments = await views_for(db, invitation_ids)
    summaries = await payment_summaries(db, invitation_ids)
    return [
        build_view(row, attachments.get(row.id, []), summaries.get(row.id, (0, False)))
        for row in rows
    ]


async def view(db: AsyncSession, row: Invitation) -> InvitationView:
    return (await invitation_views(db, [row]))[0]


async def owned(db: AsyncSession, invitation_id: UUID, owner: UUID, revision: int) -> Invitation:
    row = await db.scalar(
        select(Invitation)
        .where(Invitation.id == invitation_id, Invitation.creator_id == owner)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Invitation not found")
    if row.revision != revision:
        raise HTTPException(409, "Stale revision")
    return row


async def lookup_public(db: AsyncSession, token: str, lock: bool = False) -> Invitation:
    query = select(Invitation).where(Invitation.token == token, Invitation.status == "published")
    row = await db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Invitation unavailable")
    if row.expires_at is None or row.expires_at <= datetime.now(UTC):
        raise HTTPException(410, "Invitation expired")
    return row


async def public(db: AsyncSession, token: str, request: Request, lock: bool = False) -> Invitation:
    row = await lookup_public(db, token, lock)
    require_access(row, request)
    return row


def creation_id(owner: UUID, request_id: UUID) -> UUID:
    # Scope the client key to its authenticated owner. No schema migration needed.
    return uuid5(owner, f"loventra:invitation:create:{request_id}")


@router.post("/invitations", status_code=201, dependencies=[Depends(same_origin)])
async def create(
    payload: InvitationCreate,
    owner: Owner,
    request_id: Annotated[UUID | None, Header(alias="Idempotency-Key")] = None,
) -> InvitationView:
    async with sessions() as db, db.begin():
        creator = await db.scalar(select(Creator).where(Creator.id == owner.id).with_for_update())
        if creator is None:
            raise HTTPException(401, "Authentication required")
        invitation_id = creation_id(owner.id, request_id) if request_id else uuid4()
        if request_id:
            existing = await db.get(Invitation, invitation_id)
            if existing is not None:
                if existing.creator_id != owner.id:
                    raise HTTPException(409, "Creation key unavailable")
                return await view(db, existing)
        if (
            await db.scalar(
                select(func.count())
                .select_from(Invitation)
                .where(Invitation.creator_id == owner.id)
            )
            or 0
        ) >= 100:
            raise HTTPException(409, "Invitation limit reached")
        result = (
            await db.execute(
                select(Template, Category, TemplateVersion)
                .join(Category, Category.id == Template.category_id)
                .join(
                    TemplateVersion,
                    (TemplateVersion.template_id == Template.id)
                    & (TemplateVersion.version == Template.published_version),
                )
                .where(
                    Template.id == payload.template_id,
                    TemplateVersion.version == payload.template_version,
                    Category.enabled,
                )
            )
        ).one_or_none()
        if result is None:
            raise HTTPException(409, "Template version unavailable")
        template, category, version = result
        snapshot = Snapshot.model_validate(
            {
                "category_id": category.id,
                "category_label": category.label,
                "icon": category.icon,
                "template": version.content,
            }
        )
        validate_content(payload.content, snapshot)
        row = Invitation(
            id=invitation_id,
            creator_id=owner.id,
            template_id=template.id,
            template_version=version.version,
            snapshot=snapshot.model_dump(mode="json"),
            content=InvitationContent.from_template(payload.content, snapshot.template).model_dump(
                mode="json"
            ),
            status="draft",
            revision=1,
            created_at=datetime.now(UTC),
            notify_attempts=0,
        )
        await configure_opening(row, payload, payload.content.scenario.opening)
        db.add(row)
        await configure_attachments(db, row, owner.id, payload)
        await validate_scenario_media(db, row, payload.content.scenario)
        return await view(db, row)


@router.post(
    "/invitations/{invitation_id}/duplicate", status_code=201, dependencies=[Depends(same_origin)]
)
async def duplicate(
    invitation_id: UUID,
    owner: Owner,
    request_id: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> InvitationView:
    # Same lock order as creation and account deletion. The key is scoped to
    # both the authenticated author and source, not a transferable capability.
    copy_id = uuid5(owner.id, f"lovrenta:invitation:duplicate:{invitation_id}:{request_id}")
    async with sessions() as db, db.begin():
        creator = await db.scalar(
            select(Creator.id).where(Creator.id == owner.id).with_for_update()
        )
        if creator is None:
            raise HTTPException(401, "Authentication required")
        existing = await db.get(Invitation, copy_id)
        if existing is not None:
            if existing.creator_id != owner.id:
                raise HTTPException(409, "Creation key unavailable")
            return await view(db, existing)
        source = await db.scalar(
            select(Invitation)
            .where(Invitation.id == invitation_id, Invitation.creator_id == owner.id)
            .with_for_update()
        )
        if source is None:
            raise HTTPException(404, "Invitation not found")
        if (
            await db.scalar(
                select(func.count())
                .select_from(Invitation)
                .where(Invitation.creator_id == owner.id)
            )
            or 0
        ) >= 100:
            raise HTTPException(409, "Invitation limit reached")
        content = InvitationContent.model_validate(source.content)
        opening = content.scenario.opening
        if opening is not None and opening.mode in ("pin", "scheduled"):
            content.scenario.opening = opening.model_copy(
                update={"mode": "none", "pin_question": "", "hint": ""}
            )
        row = Invitation(
            id=copy_id,
            creator_id=owner.id,
            template_id=source.template_id,
            template_version=source.template_version,
            snapshot=Snapshot.model_validate(source.snapshot).model_dump(mode="json"),
            content=content.model_dump(mode="json"),
            status="draft",
            revision=1,
            created_at=datetime.now(UTC),
            notify_attempts=0,
        )
        db.add(row)
        await configure_attachments(
            db, row, owner.id, AttachmentSettings(media_ids=await ids(db, source))
        )
        await validate_scenario_media(db, row, content.scenario)
        return await view(db, row)


@router.get("/invitations/creation/{request_id}")
async def creation_result(request_id: UUID, owner: Owner) -> InvitationView:
    async with sessions() as db, db.begin():
        # Serialize with create() so a committed response can be recovered.
        await db.scalar(select(Creator.id).where(Creator.id == owner.id).with_for_update())
        row = await db.get(Invitation, creation_id(owner.id, request_id))
        if row is None or row.creator_id != owner.id:
            raise HTTPException(404, "Creation not found")
        return await view(db, row)


@router.get("/invitations")
async def listing(owner: Owner) -> list[InvitationView]:
    async with sessions() as db:
        rows = await db.scalars(
            select(Invitation)
            .where(Invitation.creator_id == owner.id)
            .order_by(Invitation.created_at.desc(), Invitation.id.desc())
            .limit(100)
        )
        return await invitation_views(db, list(rows))


@router.put("/invitations/{invitation_id}", dependencies=[Depends(same_origin)])
async def update(invitation_id: UUID, payload: InvitationUpdate, owner: Owner) -> InvitationView:
    async with sessions() as db, db.begin():
        row = await owned(db, invitation_id, owner.id, payload.revision)
        await guard_mutation(db, row.id)
        if row.status == "published":
            await consume_credit(db, row)
        elif row.status != "draft":
            raise HTTPException(409, "Invitation not editable")
        snapshot = Snapshot.model_validate(row.snapshot)
        validate_content(payload.content, snapshot)
        previous_opening = opening_of(row)
        personalization = payload.content
        if (
            "opening" not in personalization.scenario.model_fields_set
            and previous_opening is not None
        ):
            personalization.scenario.opening = previous_opening
        await configure_opening(row, payload, personalization.scenario.opening, previous_opening)
        await configure_attachments(db, row, owner.id, payload)
        if "scenario" not in personalization.model_fields_set:
            personalization = personalization.model_copy(
                update={"scenario": InvitationContent.model_validate(row.content).scenario}
            )
        if (
            row.meeting_agreement is not None
            and personalization.scenario.meeting
            != InvitationContent.model_validate(row.content).scenario.meeting
        ):
            raise HTTPException(409, "Meeting plan cannot change after agreement starts")
        await validate_scenario_media(db, row, personalization.scenario)
        row.content = InvitationContent.from_template(
            personalization, snapshot.template
        ).model_dump(mode="json")
        row.revision += 1
        return await view(db, row)


@router.post("/invitations/{invitation_id}/revoke", dependencies=[Depends(same_origin)])
async def revoke(invitation_id: UUID, payload: Revision, owner: Owner) -> InvitationView:
    async with sessions() as db, db.begin():
        row = await owned(db, invitation_id, owner.id, payload.revision)
        if row.status != "published":
            raise HTTPException(409, "Invitation is not published")
        await guard_mutation(db, row.id)
        row.status, row.token = "revoked", None
        row.revision += 1
        return await view(db, row)


@router.delete("/invitations/{invitation_id}", status_code=204, dependencies=[Depends(same_origin)])
async def remove(invitation_id: UUID, payload: Revision, owner: Owner) -> None:
    async with sessions() as db, db.begin():
        row = await owned(db, invitation_id, owner.id, payload.revision)
        if row.status == "published":
            raise HTTPException(409, "Revoke before deletion")
        await guard_mutation(db, row.id)
        await db.delete(row)


@router.get("/public/invitations/{token}/access")
async def access_status(token: Token, request: Request) -> AccessStatus:
    async with sessions() as db, db.begin():
        row = await lookup_public(db, token, True)
        start_timer(row, datetime.now(UTC))
        return status(row, request)


@router.post(
    "/public/invitations/{token}/unlock", status_code=204, dependencies=[Depends(same_origin)]
)
async def unlock(token: Token, payload: UnlockRequest, response: Response) -> None:
    async with sessions() as db, db.begin():
        row = await lookup_public(db, token, True)
        result = await verify_pin(row, payload.pin)
    if result != 204:
        raise HTTPException(result, "PIN unavailable or incorrect")
    set_grant(row, response)


@router.get("/public/invitations/{token}")
async def recipient(token: Token, request: Request) -> PublicInvitation:
    async with sessions() as db:
        row = await public(db, token, request)
        snapshot = Snapshot.model_validate(row.snapshot)
        attachments = await views(db, row)
        assert row.expires_at is not None
        return PublicInvitation(
            category_id=snapshot.category_id,
            title=InvitationContent.model_validate(row.content).scenario.titles.get("message")
            or snapshot.template.title,
            default_message=snapshot.template.message,
            icon=snapshot.icon,
            animation=snapshot.template.animation,
            colors=snapshot.template.colors,
            content=InvitationContent.model_validate(row.content),
            attachments=attachments,
            responded=row.responded_at is not None,
            expires_at=row.expires_at,
            meeting_agreement=MeetingAgreement.model_validate(row.meeting_agreement)
            if row.meeting_agreement
            else None,
        )


@router.post(
    "/public/invitations/{token}/open", status_code=204, dependencies=[Depends(same_origin)]
)
async def opened(token: Token, request: Request) -> None:
    async with sessions() as db, db.begin():
        row = await public(db, token, request, True)
        if row.opened_at is None:
            row.opened_at = datetime.now(UTC)
            await enqueue(db, row.creator_id, f"opened:{row.id}", "opened", invitation_id=row.id)


@router.post(
    "/public/invitations/{token}/reply", status_code=204, dependencies=[Depends(same_origin)]
)
async def reply(token: Token, payload: RecipientReply, request: Request) -> None:
    async with sessions() as db, db.begin():
        row = await public(db, token, request, True)
        if row.responded_at is not None:
            if row.response and RecipientReply.model_validate(row.response) == payload:
                return
            raise HTTPException(409, "Already answered")
        content = InvitationContent.model_validate(row.content)
        if not content.accepts(payload):
            raise HTTPException(422, "Invalid response")
        now = datetime.now(UTC)
        if row.opened_at is None:
            row.opened_at = now
            await enqueue(db, row.creator_id, f"opened:{row.id}", "opened", invitation_id=row.id)
        plan = content.scenario.meeting
        if payload.decision == "accepted" and plan is not None and plan.negotiate:
            row.meeting_agreement = MeetingAgreement.initial(plan, payload, now).model_dump(
                mode="json"
            )
        row.response, row.responded_at, row.notify_after = (
            payload.model_dump(mode="json", exclude_none=True),
            now,
            now,
        )


@router.get("/public/invitations/{token}/media/{asset_id}")
async def public_media(token: Token, request: Request, asset_id: UUID) -> FileResponse:
    async with sessions() as db:
        row = await public(db, token, request)
        if asset_id not in await ids(db, row):
            raise HTTPException(404, "Media not found")
        media = await db.get(MediaAsset, asset_id)
        if media is None:
            raise HTTPException(404, "Media not found")
        destination = FilePath(settings.media_root) / media.id.hex
        if not destination.is_file():
            raise HTTPException(404, "Media not found")
        return FileResponse(
            destination,
            media_type=media.mime,
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )


@router.get("/admin/invitations")
async def admin_listing(
    _: Admin,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
    status: Status | None = None,
    creator_id: UUID | None = None,
) -> AdminInvitationPage:
    async with sessions() as db:
        query = select(Invitation)
        if status is not None:
            query = query.where(Invitation.status == status)
        if creator_id is not None:
            query = query.where(Invitation.creator_id == creator_id)
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = await db.scalars(
            query.order_by(Invitation.created_at.desc(), Invitation.id).limit(limit).offset(offset)
        )
        return AdminInvitationPage(
            items=[AdminInvitation.model_validate(row, from_attributes=True) for row in rows],
            total=total,
        )


@router.post("/admin/invitations/{invitation_id}/revoke", dependencies=[Depends(same_origin)])
async def admin_revoke(invitation_id: UUID, payload: Revision, actor: Admin) -> AdminInvitation:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(
            select(Invitation).where(Invitation.id == invitation_id).with_for_update()
        )
        if row is None:
            raise HTTPException(404, "Invitation not found")
        if row.revision != payload.revision or row.status != "published":
            raise HTTPException(409, "Stale revision or status")
        row.status, row.token = "revoked", None
        row.revision += 1
        record(db, actor, "invitation.revoked", str(row.id))
        return AdminInvitation.model_validate(row, from_attributes=True)
