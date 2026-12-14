"""Opt-in author reminders for confirmed meetings, processed by the existing bot."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import AwareDatetime
from sqlalchemy import DateTime, ForeignKey, Index, String, select
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.router import same_origin, sessions
from app.catalog.contracts import Contract
from app.core.installation import telegram_settings
from app.db import Base
from app.identity.models import Creator
from app.identity.router import CreatorView, me
from app.invitations.contracts import MeetingDetails, RecipientReply
from app.invitations.meeting import owner_row, read_agreement
from app.invitations.models import Invitation

router = APIRouter(prefix="/api/invitations", tags=["invitations"])
Owner = Annotated[CreatorView, Depends(me)]
Lead = Literal[15, 60, 1440]
ReminderStatus = Literal["ready", "sending", "sent", "cancelled", "failed", "uncertain"]


class MeetingReminder(Base):
    __tablename__ = "meeting_reminders"
    invitation_id: Mapped[UUID] = mapped_column(
        ForeignKey("invitations.id", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[int]
    meeting_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lead_minutes: Mapped[int]
    status: Mapped[str] = mapped_column(String(16))
    attempts: Mapped[int]


Index("ix_meeting_reminders_status_available", MeetingReminder.status, MeetingReminder.available_at)


class ReminderRequest(Contract):
    version: int
    meeting_at: AwareDatetime
    lead_minutes: Lead


class ReminderView(Contract):
    version: int
    meeting_at: datetime
    due_at: datetime
    lead_minutes: Lead
    status: ReminderStatus


class ReminderConfig(Contract):
    available: bool
    reminder: ReminderView | None = None


def view(row: MeetingReminder) -> ReminderView:
    return ReminderView.model_validate(row, from_attributes=True)


def confirmed_details(row: Invitation) -> tuple[int, MeetingDetails]:
    if row.meeting_agreement is not None:
        agreement = read_agreement(row)
        if agreement.status != "confirmed":
            raise HTTPException(409, "Meeting must be confirmed")
        return agreement.version, agreement.details
    if row.response is not None:
        reply = RecipientReply.model_validate(row.response)
        if reply.decision == "accepted":
            return 0, MeetingDetails(
                date=reply.answers.get("date", ""),
                time=reply.answers.get("time", ""),
                place=reply.answers.get("place", ""),
                location=reply.location,
            )
    raise HTTPException(409, "Meeting must be accepted")


def validate_time(
    row: Invitation, payload: ReminderRequest, now: datetime
) -> tuple[datetime, datetime]:
    version, details = confirmed_details(row)
    if version != payload.version:
        raise HTTPException(409, "Meeting version changed")
    local = payload.meeting_at
    if (
        local.second
        or local.microsecond
        or local.date().isoformat() != details.date
        or local.strftime("%H:%M") != details.time
    ):
        raise HTTPException(422, "Meeting time differs from confirmed details")
    offset = local.utcoffset()
    if (
        offset is None
        or not timedelta(hours=-12) <= offset <= timedelta(hours=14)
        or offset.total_seconds() % 60
    ):
        raise HTTPException(422, "Invalid timezone offset")
    meeting_at = local.astimezone(UTC)
    due = meeting_at - timedelta(minutes=payload.lead_minutes)
    if (
        due <= now
        or row.expires_at is None
        or due >= row.expires_at
        or meeting_at > now + timedelta(days=366)
    ):
        raise HTTPException(
            422, "Reminder must be in the future, before expiry and within one year"
        )
    return meeting_at, due


def active(row: Invitation | None, reminder: MeetingReminder, now: datetime) -> bool:
    if row is None or row.status != "published" or not row.expires_at or row.expires_at <= now:
        return False
    try:
        version, _ = confirmed_details(row)
    except HTTPException:
        return False
    return version == reminder.version and now < reminder.meeting_at


@router.get("/{invitation_id}/reminder")
async def get_reminder(invitation_id: UUID, owner: Owner, response: Response) -> ReminderConfig:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        await owner_row(db, invitation_id, owner)
        creator = await db.get(Creator, owner.id)
        reminder = await db.get(MeetingReminder, invitation_id)
        return ReminderConfig(
            available=bool(
                telegram_settings().bot_enabled and creator and creator.telegram_notifications
            ),
            reminder=view(reminder) if reminder else None,
        )


@router.put("/{invitation_id}/reminder", dependencies=[Depends(same_origin)])
async def schedule_reminder(
    invitation_id: UUID, payload: ReminderRequest, owner: Owner, response: Response
) -> ReminderView:
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        row = await owner_row(db, invitation_id, owner, True)
        creator = await db.get(Creator, owner.id)
        if (
            not telegram_settings().bot_enabled
            or not creator
            or not creator.telegram_notifications
            or creator.telegram_id is None
            or not 0 < creator.telegram_id < 2**52
        ):
            raise HTTPException(409, "Enable Telegram notifications first")
        meeting_at, due = validate_time(row, payload, now)
        reminder = await db.get(MeetingReminder, invitation_id, with_for_update=True)
        if reminder and reminder.status == "sending":
            raise HTTPException(409, "Reminder is being sent")
        if (
            reminder
            and reminder.version == payload.version
            and reminder.meeting_at == meeting_at
            and reminder.lead_minutes == payload.lead_minutes
            and reminder.status in ("ready", "sent", "uncertain")
        ):
            return view(reminder)
        if reminder and reminder.status in ("sent", "uncertain"):
            raise HTTPException(409, "Reminder already sent or unconfirmed")
        if reminder is None:
            reminder = MeetingReminder(
                invitation_id=invitation_id,
                version=payload.version,
                meeting_at=meeting_at,
                due_at=due,
                available_at=due,
                lead_minutes=payload.lead_minutes,
                status="ready",
                attempts=0,
            )
            db.add(reminder)
        else:
            reminder.version, reminder.meeting_at, reminder.due_at = (
                payload.version,
                meeting_at,
                due,
            )
            reminder.available_at, reminder.lead_minutes, reminder.status, reminder.attempts = (
                due,
                payload.lead_minutes,
                "ready",
                0,
            )
        await db.flush()
        result = view(reminder)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.delete("/{invitation_id}/reminder", dependencies=[Depends(same_origin)])
async def cancel_reminder(invitation_id: UUID, owner: Owner, response: Response) -> ReminderView:
    async with sessions() as db, db.begin():
        await owner_row(db, invitation_id, owner, True)
        reminder = await db.get(MeetingReminder, invitation_id, with_for_update=True)
        if reminder is None:
            raise HTTPException(404, "Reminder not found")
        if reminder.status not in ("ready", "cancelled"):
            raise HTTPException(409, "Reminder cannot be cancelled")
        reminder.status = "cancelled"
        result = view(reminder)
    response.headers["Cache-Control"] = "no-store"
    return result


async def deliver_reminder(bot: Bot) -> None:
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        reminder = await db.scalar(
            select(MeetingReminder)
            .where(
                MeetingReminder.status.in_(("ready", "sending")),
                MeetingReminder.available_at <= now,
            )
            .order_by(MeetingReminder.available_at, MeetingReminder.invitation_id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if reminder is None:
            return
        if reminder.status == "sending":
            reminder.status = "uncertain"
            return
        reminder.status, reminder.available_at = "sending", now + timedelta(minutes=5)
        reminder.attempts += 1
        invitation_id = reminder.invitation_id
    async with sessions() as db, db.begin():
        invitation = await db.scalar(
            select(Invitation).where(Invitation.id == invitation_id).with_for_update()
        )
        reminder = await db.get(MeetingReminder, invitation_id, with_for_update=True)
        if not reminder or reminder.status != "sending":
            return
        now = datetime.now(UTC)
        if not active(invitation, reminder, now):
            reminder.status = "cancelled"
            return
        assert invitation is not None
        creator = await db.get(Creator, invitation.creator_id)
        if (
            not creator
            or not creator.telegram_notifications
            or creator.telegram_id is None
            or not 0 < creator.telegram_id < 2**52
        ):
            reminder.status = "cancelled"
            return
        if now > reminder.due_at + timedelta(hours=1):
            reminder.status = "failed"
            return
        try:
            await asyncio.wait_for(
                bot.send_message(
                    creator.telegram_id,
                    "Напоминание: скоро согласованная встреча. Актуальные детали доступны в личном кабинете Lovrenta.",
                ),
                timeout=15,
            )
        except TelegramRetryAfter as exc:
            next_attempt = now + timedelta(seconds=max(5, exc.retry_after))
            if reminder.attempts >= 5 or next_attempt >= reminder.meeting_at:
                reminder.status = "failed"
            else:
                reminder.status, reminder.available_at = "ready", next_attempt
        except (TelegramForbiddenError, TelegramBadRequest):
            reminder.status = "failed"
        except Exception:
            reminder.status = "uncertain"
        else:
            reminder.status = "sent"
