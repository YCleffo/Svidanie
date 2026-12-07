from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import ColumnElement, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.branding.models import Branding
from app.config import settings
from app.invitations.contracts import AttachmentSettings, MediaView
from app.invitations.models import Invitation, InvitationAttachment
from app.media.models import MediaAsset


def referenced(asset_id: UUID | None = None) -> ColumnElement[bool]:
    key = MediaAsset.id if asset_id is None else asset_id
    return (
        select(InvitationAttachment.invitation_id)
        .where(InvitationAttachment.media_id == key)
        .exists()
    )


async def ids(db: AsyncSession, row: Invitation) -> list[UUID]:
    return list(
        await db.scalars(
            select(InvitationAttachment.media_id)
            .where(InvitationAttachment.invitation_id == row.id)
            .order_by(InvitationAttachment.position)
        )
    )


async def views_for(db: AsyncSession, invitation_ids: list[UUID]) -> dict[UUID, list[MediaView]]:
    if not invitation_ids:
        return {}
    result = await db.execute(
        select(InvitationAttachment.invitation_id, MediaAsset)
        .join(MediaAsset, MediaAsset.id == InvitationAttachment.media_id)
        .where(InvitationAttachment.invitation_id.in_(invitation_ids))
        .order_by(InvitationAttachment.invitation_id, InvitationAttachment.position)
    )
    grouped: dict[UUID, list[MediaView]] = {}
    for invitation_id, asset in result:
        grouped.setdefault(invitation_id, []).append(
            MediaView.model_validate(asset, from_attributes=True)
        )
    return grouped


async def views(db: AsyncSession, row: Invitation) -> list[MediaView]:
    return (await views_for(db, [row.id])).get(row.id, [])


async def configure_attachments(
    db: AsyncSession, row: Invitation, owner: UUID, payload: AttachmentSettings
) -> None:
    if "media_ids" not in payload.model_fields_set:
        return
    selected = payload.media_ids
    previous = await ids(db, row)
    # Lock previous AND requested media in deterministic order, including removals.
    all_ids = sorted(set(previous + selected))
    assets = list(
        await db.scalars(
            select(MediaAsset)
            .where(MediaAsset.id.in_(all_ids))
            .order_by(MediaAsset.id)
            .with_for_update()
        )
    )
    by_id = {asset.id: asset for asset in assets}
    if set(selected) - set(previous):
        branding = await db.get(Branding, 1)
        if branding is None or not branding.media_enabled:
            raise HTTPException(403, "Media disabled")
    for asset_id in selected:
        asset = by_id.get(asset_id)
        if asset is None or asset.creator_id != owner:
            raise HTTPException(404, "Media not found")
        if (
            asset.expires_at <= datetime.now(UTC)
            and not await db.scalar(select(referenced(asset_id)))
        ) or not (Path(settings.media_root) / asset_id.hex).is_file():
            raise HTTPException(404, "Media not found")
    await db.execute(
        delete(InvitationAttachment).where(InvitationAttachment.invitation_id == row.id)
    )
    await db.flush()
    for position, asset_id in enumerate(selected):
        db.add(InvitationAttachment(invitation_id=row.id, media_id=asset_id, position=position))
    await db.flush()
