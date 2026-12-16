"""Private, reusable visual presets. Never stores invitation access or recipient data."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from sqlalchemy import DateTime, ForeignKey, String, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.router import same_origin, sessions
from app.catalog.contracts import Background, Contract, Slug, TemplateContent, Theme, theme_allowed
from app.catalog.models import Category, Template, TemplateVersion
from app.db import Base
from app.identity.models import Creator
from app.identity.router import CreatorView, me

router = APIRouter(prefix="/api/identity/presets", tags=["invitations"])
Owner = Annotated[CreatorView, Depends(me)]
OpeningEffect = Literal["none", "confetti", "hearts", "sparkles", "stars", "petals", "balloons"]


class VisualPreset(Base):
    __tablename__ = "visual_presets"
    creator_id: Mapped[UUID] = mapped_column(
        ForeignKey("creators.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    template_id: Mapped[str] = mapped_column(String(64))
    theme: Mapped[str] = mapped_column(String(20))
    background: Mapped[dict[str, object]] = mapped_column(JSONB)
    opening_effect: Mapped[str] = mapped_column(String(20))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PresetSettings(Contract):
    name: str = Field(min_length=1, max_length=60)
    template_id: Slug
    theme: Theme
    background: Background
    opening_effect: OpeningEffect


class PresetView(PresetSettings):
    id: UUID
    updated_at: datetime


def preset_view(row: VisualPreset) -> PresetView:
    return PresetView.model_validate(row, from_attributes=True)


def validate_design(payload: PresetSettings, template: TemplateContent) -> None:
    if not theme_allowed(payload.theme, template.themes) or not template.background.allows(
        payload.background
    ):
        raise HTTPException(422, "Design is not available for this template")


async def lock_owner(db: AsyncSession, owner: CreatorView) -> None:
    if await db.scalar(select(Creator.id).where(Creator.id == owner.id).with_for_update()) is None:
        raise HTTPException(401, "Authentication required")


@router.get("")
async def list_presets(owner: Owner, response: Response) -> list[PresetView]:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        rows = await db.scalars(
            select(VisualPreset)
            .where(VisualPreset.creator_id == owner.id)
            .order_by(VisualPreset.updated_at.desc(), VisualPreset.id)
        )
        return [preset_view(row) for row in rows]


@router.put("/{preset_id}", dependencies=[Depends(same_origin)])
async def save_preset(
    preset_id: UUID, payload: PresetSettings, owner: Owner, response: Response
) -> PresetView:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await lock_owner(db, owner)
        version = await db.scalar(
            select(TemplateVersion)
            .join(
                Template,
                (TemplateVersion.template_id == Template.id)
                & (TemplateVersion.version == Template.published_version),
            )
            .join(Category, Template.category_id == Category.id)
            .where(Template.id == payload.template_id, Category.enabled)
        )
        if version is None:
            raise HTTPException(409, "Template is unavailable")
        validate_design(payload, TemplateContent.model_validate(version.content))
        row = await db.get(VisualPreset, (owner.id, preset_id))
        if row is None:
            count = await db.scalar(
                select(func.count())
                .select_from(VisualPreset)
                .where(VisualPreset.creator_id == owner.id)
            )
            if (count or 0) >= 15:
                raise HTTPException(409, "Preset limit reached")
            row = VisualPreset(creator_id=owner.id, id=preset_id)
            db.add(row)
        row.name, row.template_id, row.theme = payload.name, payload.template_id, payload.theme
        row.background = payload.background.model_dump(mode="json")
        row.opening_effect = payload.opening_effect
        row.updated_at = datetime.now(UTC)
        await db.flush()
        return preset_view(row)


@router.delete("/{preset_id}", status_code=204, dependencies=[Depends(same_origin)])
async def delete_preset(preset_id: UUID, owner: Owner, response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await lock_owner(db, owner)
        row = await db.get(VisualPreset, (owner.id, preset_id))
        if row is not None:
            await db.delete(row)
