"""Calendar reminder persistence and delivery on the isolated CI database."""

import asyncio
from collections.abc import Awaitable
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

from aiogram import Bot
from fastapi import HTTPException, Response

from app.auth.router import sessions
from app.auth.security import new_token
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate, MeetingAgreement, MeetingDetails
from app.invitations.models import Invitation
from app.invitations.reminders import (
    MeetingReminder,
    ReminderRequest,
    cancel_reminder,
    deliver_reminder,
    get_reminder,
    schedule_reminder,
)
from app.invitations.router import create


async def expect_status(operation: Awaitable[object], status: int) -> None:
    try:
        await operation
    except HTTPException as exc:
        assert exc.status_code == status, (exc.status_code, status)
    else:
        raise AssertionError(f"Expected HTTP {status}")


async def main() -> None:
    assert settings.deployment_mode == "local"
    assert settings.payment_mode == "mock" and settings.payment_test_guard == "isolated-ci-only"
    assert settings.telegram_bot_token == "synthetic-test-token"
    owner_id, other_id = uuid4(), uuid4()
    async with sessions() as db, db.begin():
        for ident in (owner_id, other_id):
            db.add(
                Creator(
                    id=ident,
                    telegram_id=int(ident.hex[:13], 16),
                    display_name="Reminder fixture",
                    telegram_notifications=True,
                )
            )
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
        version = template.published_version
    owner = CreatorView(id=owner_id, display_name="Reminder fixture", username=None)
    other = CreatorView(id=other_id, display_name="Other fixture", username=None)
    now = datetime.now(UTC)
    meeting_at = now.replace(second=0, microsecond=0) + timedelta(days=2)
    payload = ReminderRequest(version=3, meeting_at=meeting_at, lead_minutes=60)
    bot = AsyncMock(spec=Bot)

    async def card() -> UUID:
        original = await create(
            InvitationCreate.model_validate(
                {
                    "template_id": "meeting",
                    "template_version": version,
                    "content": {
                        "recipient": "Fixture",
                        "message": "Meeting",
                        "theme": "rose",
                        "scenario": {"meeting": {"negotiate": True}},
                    },
                }
            ),
            owner,
        )
        async with sessions() as db, db.begin():
            row = await db.get(Invitation, original.id)
            assert row is not None
            row.status, row.token, row.expires_at = (
                "published",
                new_token(),
                now + timedelta(days=3),
            )
            row.meeting_agreement = MeetingAgreement(
                version=3,
                status="confirmed",
                proposer="author",
                fields=["date", "time"],
                details=MeetingDetails(
                    date=meeting_at.date().isoformat(), time=meeting_at.strftime("%H:%M")
                ),
                updated_at=now,
            ).model_dump(mode="json")
        return original.id

    async def due(ident: UUID) -> None:
        async with sessions() as db, db.begin():
            row = await db.get(MeetingReminder, ident)
            assert row is not None
            row.available_at = row.due_at = datetime.now(UTC) - timedelta(seconds=1)

    async def status(ident: UUID) -> str:
        async with sessions() as db:
            row = await db.get(MeetingReminder, ident)
            assert row is not None
            return row.status

    with patch.object(settings, "bot_enabled", True):
        ident = await card()
        await expect_status(get_reminder(ident, other, Response()), 404)
        first = await schedule_reminder(ident, payload, owner, Response())
        assert first.status == "ready" and first.due_at == meeting_at - timedelta(hours=1)
        assert first == await schedule_reminder(ident, payload, owner, Response())
        await deliver_reminder(bot)
        bot.send_message.assert_not_awaited()
        assert (await cancel_reminder(ident, owner, Response())).status == "cancelled"
        await schedule_reminder(ident, payload, owner, Response())
        await due(ident)
        await asyncio.gather(deliver_reminder(bot), deliver_reminder(bot))
        assert await status(ident) == "sent"
        assert bot.send_message.await_count == 1

        ident = await card()
        await schedule_reminder(ident, payload, owner, Response())
        async with sessions() as db, db.begin():
            invitation = await db.get(Invitation, ident)
            assert invitation is not None and invitation.meeting_agreement is not None
            invitation.meeting_agreement = {
                **invitation.meeting_agreement,
                "status": "cancelled",
                "version": 4,
            }
        await due(ident)
        await deliver_reminder(bot)
        assert await status(ident) == "cancelled"
        assert bot.send_message.await_count == 1

        ident = await card()
        await schedule_reminder(ident, payload, owner, Response())
        await due(ident)
        bot.send_message.side_effect = TimeoutError()
        await deliver_reminder(bot)
        assert await status(ident) == "uncertain"
        await deliver_reminder(bot)
        assert bot.send_message.await_count == 2

    await engine.dispose()
    print(
        "R4_REMINDER_PASS: persistence, owner isolation, cancel, concurrent delivery, cancelled meeting, ambiguous outcome"
    )


if __name__ == "__main__":
    asyncio.run(main())
