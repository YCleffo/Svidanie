"""Home page FAQ items managed from the administration panel."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import Boolean, DateTime, Integer, String, Text, func, select
from sqlalchemy.orm import Mapped, mapped_column

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.db import Base

router = APIRouter(prefix="/api", tags=["home-faq"])
MAX_ITEMS = 50
MAX_POSITION = 1000


class HomeFaqItem(Base):
    __tablename__ = "home_faq_items"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    question: Mapped[str] = mapped_column(String(200))
    answer: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


def non_empty(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("Field must not be empty")
    return stripped


class HomeFaqInput(BaseModel):
    question: str = Field(min_length=1, max_length=200)
    answer: str = Field(min_length=1, max_length=4000)
    # None keeps the current position on update and appends on create.
    position: Annotated[int | None, Field(ge=0, le=MAX_POSITION)] = None
    active: bool = True

    _question = field_validator("question")(non_empty)
    _answer = field_validator("answer")(non_empty)


class PublicHomeFaqItem(BaseModel):
    id: UUID
    question: str
    answer: str

    model_config = {"from_attributes": True}


class PublicHomeFaq(BaseModel):
    items: list[PublicHomeFaqItem]


class HomeFaqView(BaseModel):
    id: UUID
    question: str
    answer: str
    position: int
    active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


def ordered_query():
    return select(HomeFaqItem).order_by(HomeFaqItem.position, HomeFaqItem.id)


@router.get("/home-faq", response_model=PublicHomeFaq)
async def public_faq(response: Response) -> PublicHomeFaq:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        rows = await db.scalars(ordered_query().where(HomeFaqItem.active))
        return PublicHomeFaq(items=[PublicHomeFaqItem.model_validate(row) for row in rows])


@router.get("/admin/home-faq")
async def admin_list(_: Actor, response: Response) -> list[HomeFaqView]:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        rows = await db.scalars(ordered_query())
        return [HomeFaqView.model_validate(row) for row in rows]


@router.post(
    "/admin/home-faq",
    response_model=HomeFaqView,
    status_code=201,
    dependencies=[Depends(same_origin)],
)
async def create_item(payload: HomeFaqInput, actor: Actor) -> HomeFaqView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        if (await db.scalar(select(func.count()).select_from(HomeFaqItem)) or 0) >= MAX_ITEMS:
            raise HTTPException(409, "FAQ item limit reached")
        position = payload.position
        if position is None:
            last = await db.scalar(select(func.max(HomeFaqItem.position)))
            position = 0 if last is None else last + 1
        row = HomeFaqItem(
            question=payload.question,
            answer=payload.answer,
            position=position,
            active=payload.active,
        )
        db.add(row)
        await db.flush()
        record(db, actor, "homefaq.created", str(row.id), f"position={row.position}")
        return HomeFaqView.model_validate(row)


@router.put(
    "/admin/home-faq/{item_id}",
    response_model=HomeFaqView,
    dependencies=[Depends(same_origin)],
)
async def update_item(item_id: UUID, payload: HomeFaqInput, actor: Actor) -> HomeFaqView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(
            select(HomeFaqItem).where(HomeFaqItem.id == item_id).with_for_update()
        )
        if row is None:
            raise HTTPException(404, "FAQ item not found")
        row.question = payload.question
        row.answer = payload.answer
        if payload.position is not None:
            row.position = payload.position
        row.active = payload.active
        row.updated_at = datetime.now(UTC)
        await db.flush()
        record(db, actor, "homefaq.updated", str(row.id), f"position={row.position}")
        return HomeFaqView.model_validate(row)


@router.delete(
    "/admin/home-faq/{item_id}",
    status_code=204,
    dependencies=[Depends(same_origin)],
)
async def delete_item(item_id: UUID, actor: Actor) -> None:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(
            select(HomeFaqItem).where(HomeFaqItem.id == item_id).with_for_update()
        )
        if row is None:
            raise HTTPException(404, "FAQ item not found")
        await db.delete(row)
        await db.flush()
        record(db, actor, "homefaq.deleted", str(item_id))
