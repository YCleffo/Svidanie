"""Exercise scheduled delivery without contacting Telegram, on an isolated CI DB."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.methods import SendMessage
from fastapi import HTTPException, Response

from app.auth.router import sessions
from app.auth.security import new_token
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate
from app.invitations.delivery import (
    DeliveryRequest,
    ScheduledDelivery,
    cancel_delivery,
    consent,
    deliver_scheduled,
    get_delivery,
    schedule,
)
from app.invitations.models import Invitation
from app.invitations.router import create


async def main() -> None:
    assert settings.deployment_mode == "local"
    assert settings.payment_mode == "mock" and settings.payment_test_guard == "isolated-ci-only"
    assert settings.telegram_bot_token == "synthetic-test-token"
    owner_id, other_id = uuid4(), uuid4()
    async with sessions() as db, db.begin():
        for ident in (owner_id, other_id):
            db.add(
                Creator(
                    id=ident, telegram_id=int(ident.hex[:13], 16), display_name="Delivery fixture"
                )
            )
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
        version = template.published_version
    owner = CreatorView(id=owner_id, display_name="Delivery fixture", username=None)
    other = CreatorView(id=other_id, display_name="Other fixture", username=None)
    bot = AsyncMock(spec=Bot)

    async def card():
        original = await create(
            InvitationCreate.model_validate(
                {
                    "template_id": "meeting",
                    "template_version": version,
                    "content": {"recipient": "Fixture", "message": "Delivery", "theme": "rose"},
                }
            ),
            owner,
        )
        async with sessions() as db, db.begin():
            row = await db.get(Invitation, original.id)
            assert row is not None
            row.status = "published"
            row.token = new_token()
            row.expires_at = datetime.now(UTC) + timedelta(days=2)
        return original.id

    async def planned():
        ident = await card()
        result = await schedule(
            ident,
            DeliveryRequest(send_at=datetime.now(UTC) + timedelta(minutes=10)),
            owner,
            Response(),
        )
        assert result.consent_url and result.status == "awaiting"
        code = result.consent_url.split("delivery_", 1)[1]
        assert len(code) == 43
        assert (await get_delivery(ident, owner, Response())).delivery is not None
        result = await get_delivery(ident, owner, Response())
        assert result.delivery and result.delivery.consent_url is None
        return ident, code

    async def due(ident: UUID) -> None:
        async with sessions() as db, db.begin():
            row = await db.get(ScheduledDelivery, ident)
            assert row is not None
            row.send_at = row.available_at = datetime.now(UTC) - timedelta(seconds=1)

    async def state(ident: UUID) -> tuple[str, int | None, str | None]:
        async with sessions() as db:
            row = await db.get(ScheduledDelivery, ident)
            assert row is not None
            return row.status, row.recipient_id, row.consent_hash

    with (
        patch("app.invitations.delivery.available", return_value=True),
        patch("app.invitations.delivery.share_origin", return_value="https://example.invalid"),
        patch("app.invitations.delivery.creator_allowed", return_value=True),
    ):
        ident, code = await planned()
        try:
            await get_delivery(ident, other, Response())
        except HTTPException as exc:
            assert exc.status_code == 404
        else:
            raise AssertionError("Owner isolation failed")
        await deliver_scheduled(bot)
        bot.send_message.assert_not_awaited()
        assert await consent(code, 101, True)
        assert not await consent(code, 102, True)
        assert not await consent(code, 102, False)
        await due(ident)
        await asyncio.gather(deliver_scheduled(bot), deliver_scheduled(bot))
        assert bot.send_message.await_count == 1
        assert await state(ident) == ("sent", None, None)
        assert not await consent(code, 101, True)
        await deliver_scheduled(bot)
        assert bot.send_message.await_count == 1

        ident, code = await planned()
        assert await consent(code, 101, True)
        assert await consent(code, 101, False)
        await due(ident)
        await deliver_scheduled(bot)
        assert await state(ident) == ("cancelled", None, None)

        ident, code = await planned()
        await due(ident)
        await deliver_scheduled(bot)
        assert await state(ident) == ("cancelled", None, None)

        ident, code = await planned()
        assert await consent(code, 101, True)
        async with sessions() as db, db.begin():
            row = await db.get(Invitation, ident)
            assert row is not None
            row.status = "revoked"
        await due(ident)
        await deliver_scheduled(bot)
        assert await state(ident) == ("cancelled", None, None)
        assert bot.send_message.await_count == 1

        ident, code = await planned()
        assert await consent(code, 101, True)
        assert (await cancel_delivery(ident, owner, Response())).status == "cancelled"

        ident, code = await planned()
        assert await consent(code, 101, True)
        await due(ident)
        bot.send_message.side_effect = TelegramRetryAfter(
            method=SendMessage(chat_id=101, text="fixture"), message="rate limit", retry_after=10
        )
        await deliver_scheduled(bot)
        assert (await state(ident))[0] == "ready"
        assert await consent(code, 101, False)

        ident, code = await planned()
        assert await consent(code, 101, True)
        await due(ident)
        bot.send_message.side_effect = TimeoutError()
        await deliver_scheduled(bot)
        assert await state(ident) == ("uncertain", None, None)
        await deliver_scheduled(bot)
        assert bot.send_message.await_count == 3

    await engine.dispose()
    print(
        "R2_DELIVERY_PASS: consent, ownership, cancellation, due time, one send, retry-after, ambiguous outcome"
    )


if __name__ == "__main__":
    asyncio.run(main())
