"""One scheduled Telegram delivery per published invitation.

Recipient consent is explicit and bound to the private chat, not a supplied username.
Ambiguous provider outcomes are never retried automatically.
"""

import asyncio
import re
from datetime import UTC, datetime, timedelta
from html import escape
from typing import Annotated, Literal
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import LinkPreviewOptions
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict
from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.router import same_origin, sessions
from app.auth.security import new_token, token_digest
from app.config import settings
from app.core.telegram_test import creator_allowed
from app.db import Base
from app.identity.models import Creator
from app.identity.router import CreatorView, enabled, me
from app.invitations.models import Invitation
from app.invitations.telegram_share import share_origin

router = APIRouter(prefix="/api/invitations", tags=["invitations"])
Owner = Annotated[CreatorView, Depends(me)]
DeliveryStatus = Literal["awaiting", "ready", "sending", "sent", "cancelled", "failed", "uncertain"]


class ScheduledDelivery(Base):
    __tablename__ = "scheduled_deliveries"
    invitation_id: Mapped[UUID] = mapped_column(
        ForeignKey("invitations.id", ondelete="CASCADE"), primary_key=True
    )
    send_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16))
    consent_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    recipient_id: Mapped[int | None] = mapped_column(BigInteger)
    attempts: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


Index(
    "ix_scheduled_deliveries_status_available",
    ScheduledDelivery.status,
    ScheduledDelivery.available_at,
)


class DeliveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    send_at: AwareDatetime


class DeliveryView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    send_at: datetime
    status: DeliveryStatus
    consent_url: str | None = None


class DeliveryConfig(BaseModel):
    available: bool
    delivery: DeliveryView | None = None


def available() -> bool:
    try:
        share_origin()
    except HTTPException:
        return False
    return enabled() and settings.bot_enabled


def finish(row: ScheduledDelivery, status: str, now: datetime) -> None:
    row.status = status
    row.updated_at = now
    row.recipient_id = None
    row.consent_hash = None


async def owned_invitation(
    db: AsyncSession, invitation_id: UUID, owner: UUID, *, lock: bool = False
) -> Invitation:
    query = select(Invitation).where(Invitation.id == invitation_id, Invitation.creator_id == owner)
    row = await db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Invitation not found")
    return row


def deliverable(row: Invitation | None, now: datetime) -> bool:
    return bool(
        row and row.status == "published" and row.token and row.expires_at and row.expires_at > now
    )


@router.get("/{invitation_id}/delivery")
async def get_delivery(invitation_id: UUID, owner: Owner, response: Response) -> DeliveryConfig:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        await owned_invitation(db, invitation_id, owner.id)
        row = await db.get(ScheduledDelivery, invitation_id)
        return DeliveryConfig(
            available=available(), delivery=DeliveryView.model_validate(row) if row else None
        )


@router.put("/{invitation_id}/delivery", dependencies=[Depends(same_origin)])
async def schedule(
    invitation_id: UUID, payload: DeliveryRequest, owner: Owner, response: Response
) -> DeliveryView:
    if not available():
        raise HTTPException(503, "Scheduled delivery unavailable")
    now = datetime.now(UTC)
    send_at = payload.send_at.astimezone(UTC)
    if not now + timedelta(minutes=2) <= send_at <= now + timedelta(days=30):
        raise HTTPException(422, "Send time must be between two minutes and 30 days from now")
    async with sessions() as db, db.begin():
        creator = await db.scalar(
            select(Creator.id).where(Creator.id == owner.id).with_for_update()
        )
        if creator is None:
            raise HTTPException(401, "Authentication required")
        invitation = await owned_invitation(db, invitation_id, owner.id, lock=True)
        if (
            not deliverable(invitation, now)
            or invitation.expires_at is None
            or send_at >= invitation.expires_at
        ):
            raise HTTPException(409, "Invitation must be published and valid at send time")
        row = await db.get(ScheduledDelivery, invitation_id, with_for_update=True)
        if row and row.status in ("ready", "sending", "sent", "uncertain"):
            raise HTTPException(
                409,
                "Cancel pending delivery first; completed or uncertain deliveries cannot be repeated",
            )
        code = new_token()
        if row is None:
            row = ScheduledDelivery(
                invitation_id=invitation_id,
                send_at=send_at,
                available_at=send_at,
                status="awaiting",
                consent_hash=token_digest(code),
                attempts=0,
                updated_at=now,
            )
            db.add(row)
        else:
            row.send_at = row.available_at = send_at
            row.status, row.attempts, row.updated_at = "awaiting", 0, now
            row.recipient_id = None
            row.consent_hash = token_digest(code)
        await db.flush()
        result = DeliveryView.model_validate(row)
        result.consent_url = f"https://t.me/{settings.telegram_bot_username}?start=delivery_{code}"
    response.headers["Cache-Control"] = "no-store"
    return result


@router.delete("/{invitation_id}/delivery", dependencies=[Depends(same_origin)])
async def cancel_delivery(invitation_id: UUID, owner: Owner, response: Response) -> DeliveryView:
    async with sessions() as db, db.begin():
        await owned_invitation(db, invitation_id, owner.id, lock=True)
        row = await db.get(ScheduledDelivery, invitation_id, with_for_update=True)
        if row is None:
            raise HTTPException(404, "Delivery not found")
        if row.status not in ("awaiting", "ready", "cancelled"):
            raise HTTPException(409, "Delivery is no longer cancellable")
        finish(row, "cancelled", datetime.now(UTC))
        result = DeliveryView.model_validate(row)
    response.headers["Cache-Control"] = "no-store"
    return result


async def consent(code: str, chat_id: int, accept: bool) -> bool:
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", code) or not creator_allowed(settings, chat_id):
        return False
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        row = await db.scalar(
            select(ScheduledDelivery)
            .where(ScheduledDelivery.consent_hash == token_digest(code))
            .with_for_update()
        )
        if row is None:
            return False
        if accept:
            if row.send_at <= now:
                return False
            if row.status == "ready":
                return row.recipient_id == chat_id
            if row.status != "awaiting":
                return False
            invitation = await db.get(Invitation, row.invitation_id)
            if not deliverable(invitation, now):
                finish(row, "cancelled", now)
                return False
            row.recipient_id, row.status, row.updated_at = chat_id, "ready", now
            return True
        if row.status != "ready" or row.recipient_id != chat_id:
            return False
        finish(row, "cancelled", now)
        return True


async def deliver_scheduled(bot: Bot) -> None:
    now = datetime.now(UTC)
    # First commit the claim. A crash or lost response after this point must
    # never cause a duplicate message. Explicit RetryAfter is safe to retry.
    async with sessions() as db, db.begin():
        row = await db.scalar(
            select(ScheduledDelivery)
            .where(
                ScheduledDelivery.status.in_(("awaiting", "ready", "sending")),
                ScheduledDelivery.available_at <= now,
            )
            .order_by(ScheduledDelivery.available_at, ScheduledDelivery.invitation_id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if row is None:
            return
        if row.status == "awaiting":
            finish(row, "cancelled", now)
            return
        if row.status == "sending":
            finish(row, "uncertain", now)
            return
        if row.send_at + timedelta(hours=1) < now:
            finish(row, "failed", now)
            return
        row.status = "sending"
        row.updated_at = now
        row.available_at = now + timedelta(minutes=5)
        row.attempts += 1
        invitation_id = row.invitation_id
    async with sessions() as db, db.begin():
        # Match owner mutations' lock order; revocation cannot race a send.
        invitation = await db.scalar(
            select(Invitation).where(Invitation.id == invitation_id).with_for_update()
        )
        row = await db.get(ScheduledDelivery, invitation_id, with_for_update=True)
        if row is None or row.status != "sending":
            return
        now = datetime.now(UTC)
        if (
            not deliverable(invitation, now)
            or row.recipient_id is None
            or not creator_allowed(settings, row.recipient_id)
        ):
            finish(row, "cancelled", now)
            return
        assert invitation is not None and invitation.token is not None
        try:
            url = share_origin() + "/invite/" + invitation.token
        except HTTPException:
            finish(row, "failed", now)
            return
        try:
            await asyncio.wait_for(
                bot.send_message(
                    row.recipient_id,
                    f'Для вас запланировано послание. <a href="{escape(url, quote=True)}">Открыть открытку</a>',
                    parse_mode="HTML",
                    link_preview_options=LinkPreviewOptions(is_disabled=True),
                ),
                timeout=15,
            )
        except TelegramRetryAfter as exc:
            next_attempt = now + timedelta(seconds=max(5, exc.retry_after))
            if (
                row.attempts >= 5
                or invitation.expires_at is None
                or next_attempt >= invitation.expires_at
            ):
                finish(row, "failed", now)
            else:
                row.status, row.available_at, row.updated_at = "ready", next_attempt, now
        except (TelegramForbiddenError, TelegramBadRequest):
            finish(row, "failed", now)
        except Exception:
            finish(row, "uncertain", now)
        else:
            finish(row, "sent", datetime.now(UTC))
