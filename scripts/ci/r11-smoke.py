"""Durable queue and notification acceptance; no real Telegram requests."""

import asyncio
from datetime import UTC, datetime
from typing import Literal, TypedDict
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
from aiogram.types import StarTransaction
from sqlalchemy import select

from app.auth.bootstrap import create
from app.auth.router import sessions
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.telegram_notifications import TelegramNotification, enqueue
from app.main import app
from app.payments.stars_receipts import StarsReceipt, process_one, store_receipt
from bot.outbox import deliver_one
from bot.stars_history import recover_transaction


class ReceiptInput(TypedDict):
    kind: Literal["payment", "refund"]
    charge_id: str
    payload: str
    user_id: int | None
    currency: str
    amount: int


async def main() -> None:
    assert settings.postgres_db.startswith("lovrenta_r11_test_")
    receipt = ReceiptInput(
        kind="payment",
        charge_id="synthetic-charge",
        payload="loventra:xtr:" + uuid4().hex,
        user_id=123,
        currency="XTR",
        amount=120,
    )
    first = await store_receipt(**receipt)
    assert first == await store_receipt(**receipt)
    with patch(
        "app.payments.stars_receipts.settle", new=AsyncMock(side_effect=RuntimeError("temporary"))
    ) as settle:
        assert await process_one()
        assert settle.await_count == 1
    async with sessions() as db, db.begin():
        row = await db.get(StarsReceipt, first)
        assert row is not None and row.status == "pending" and row.attempts == 1
        row.available_at = datetime.now(UTC)
    with patch("app.payments.stars_receipts.settle", new=AsyncMock(return_value=True)) as settle:
        assert await process_one()
        assert not await process_one()
        assert settle.await_count == 1
    assert await store_receipt(**receipt) == first
    async with sessions() as db:
        row = await db.get(StarsReceipt, first)
        assert row is not None and row.status == "processed" and row.attempts == 2
    conflicting: ReceiptInput = {**receipt, "amount": 121}
    await store_receipt(**conflicting)
    async with sessions() as db:
        row = await db.get(StarsReceipt, first)
        assert row is not None and row.status == "review" and row.reason == "conflicting_receipt"
    await create("r11-admin", "test-only-security-password")
    headers = {"Origin": "http://test"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        path = "/api/admin/operations"
        assert (await client.get(path + "/queues")).status_code == 401
        assert (
            await client.post(
                "/api/auth/login",
                json={"login": "r11-admin", "password": "test-only-security-password"},
                headers=headers,
            )
        ).status_code == 200
        response = await client.get(path + "/queues")
        assert response.status_code == 200, response.text
        assert response.json()["receipts"]["review"] == 1
        assert len(response.json()["review"]) == 1
        next_page = await client.get(path + "/queues", params={"offset": 1, "limit": 1})
        assert next_page.status_code == 200
        assert next_page.json()["receipts"]["review"] == 1
        assert next_page.json()["review"] == []
        assert "synthetic-charge" not in response.text
        assert (
            await client.post(f"{path}/receipts/{first}/retry", headers=headers)
        ).status_code == 409
    async with sessions() as db, db.begin():
        creator = Creator(
            telegram_id=123, display_name="Synthetic", username=None, telegram_notifications=True
        )
        db.add(creator)
        await db.flush()
        creator_id = creator.id
        await enqueue(db, creator_id, "support:synthetic", "support_reply")
        await enqueue(db, creator_id, "support:synthetic", "support_reply")
    bot = AsyncMock()
    bot.send_message.side_effect = RuntimeError("temporary")
    await deliver_one(bot)
    async with sessions() as db, db.begin():
        rows = list(await db.scalars(select(TelegramNotification)))
        assert len(rows) == 1 and rows[0].attempts == 1 and rows[0].completed_at is None
        rows[0].available_at = datetime.now(UTC)
    bot.send_message.side_effect = None
    await deliver_one(bot)
    await deliver_one(bot)
    assert bot.send_message.await_count == 2
    async with sessions() as db, db.begin():
        creator = await db.get(Creator, creator_id)
        assert creator is not None
        creator.telegram_notifications = False
        await enqueue(db, creator_id, "refund:synthetic", "stars_refund")
    await deliver_one(bot)
    assert bot.send_message.await_count == 2
    async with sessions() as db:
        outcomes = set(await db.scalars(select(TelegramNotification.outcome)))
        assert outcomes == {"sent", "skipped"}
    transaction = StarTransaction.model_validate(
        {
            "id": "history-only-charge",
            "amount": 80,
            "date": int(datetime.now(UTC).timestamp()),
            "source": {
                "type": "user",
                "transaction_type": "invoice_payment",
                "user": {"id": 123, "is_bot": False, "first_name": "Synthetic"},
                "invoice_payload": "loventra:xtr:" + uuid4().hex,
            },
        }
    )
    assert await recover_transaction(transaction)
    assert await recover_transaction(transaction)
    async with sessions() as db:
        recovered = await db.scalar(
            select(StarsReceipt).where(StarsReceipt.charge_id == "history-only-charge")
        )
        assert recovered is not None and recovered.amount == 80 and recovered.status == "pending"
    await engine.dispose()
    print(
        "R11_PASS: durable inbox, duplicates, retry, conflict review, admin ACL, privacy, notification retry, opt-out"
    )


if __name__ == "__main__":
    asyncio.run(main())
