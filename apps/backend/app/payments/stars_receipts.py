"""Durable inbox for trusted Telegram payment receipts, not a public API."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import BigInteger, CheckConstraint, DateTime, String, UniqueConstraint, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.router import sessions
from app.core.worker_health import pulse
from app.db import Base
from app.payments.stars_service import refund_update, settle

logger = logging.getLogger(__name__)
Kind = Literal["payment", "refund"]


class StarsReceipt(Base):
    __tablename__ = "stars_receipts"
    __table_args__ = (
        UniqueConstraint("kind", "charge_id", name="uq_stars_receipt"),
        CheckConstraint("kind IN ('payment','refund')", name="ck_stars_receipt_kind"),
        CheckConstraint("amount > 0 AND attempts >= 0", name="ck_stars_receipt_amount"),
        CheckConstraint(
            "status IN ('pending','processed','review')", name="ck_stars_receipt_status"
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    charge_id: Mapped[str] = mapped_column(String(255))
    payload: Mapped[str] = mapped_column(String(128))
    user_id: Mapped[int | None] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    amount: Mapped[int]
    status: Mapped[str] = mapped_column(String(12))
    attempts: Mapped[int]
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(String(40))


async def store_receipt(
    *, kind: Kind, charge_id: str, payload: str, user_id: int | None, currency: str, amount: int
) -> UUID:
    if (
        not charge_id
        or len(charge_id) > 255
        or len(payload) > 128
        or len(currency) != 3
        or not 0 < amount <= 2147483647
    ):
        raise ValueError("Invalid receipt envelope")
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        await db.execute(
            insert(StarsReceipt)
            .values(
                id=uuid4(),
                kind=kind,
                charge_id=charge_id,
                payload=payload,
                user_id=user_id,
                currency=currency,
                amount=amount,
                status="pending",
                attempts=0,
                available_at=now,
                created_at=now,
            )
            .on_conflict_do_nothing(constraint="uq_stars_receipt")
        )
        row = await db.scalar(
            select(StarsReceipt)
            .where(StarsReceipt.kind == kind, StarsReceipt.charge_id == charge_id)
            .with_for_update()
        )
        if row is None:
            raise RuntimeError("Receipt persistence failed")
        if (row.payload, row.currency, row.amount) != (payload, currency, amount) or (
            kind == "payment" and row.user_id != user_id
        ):
            row.status, row.reason = "review", "conflicting_receipt"
            row.completed_at = now
        return row.id


async def process_one() -> bool:
    # Holding the inbox row lock while settling prevents simultaneous processing
    # by two workers. Settlement has independent idempotent order transactions.
    # If the process dies after settlement, the inbox retry is safe.
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        row = await db.scalar(
            select(StarsReceipt)
            .where(StarsReceipt.status == "pending", StarsReceipt.available_at <= now)
            .order_by(StarsReceipt.available_at, StarsReceipt.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if row is None:
            return False
        row.attempts += 1
        try:
            async with asyncio.timeout(20):
                if row.kind == "payment":
                    delivered = await settle(
                        user_id=row.user_id or 0,
                        payload=row.payload,
                        currency=row.currency,
                        amount=row.amount,
                        charge_id=row.charge_id,
                    )
                    if not delivered:
                        row.status, row.reason = "review", "benefits_not_delivered"
                    else:
                        row.status, row.reason = "processed", None
                else:
                    await refund_update(
                        payload=row.payload,
                        currency=row.currency,
                        amount=row.amount,
                        charge_id=row.charge_id,
                    )
                    row.status, row.reason = "processed", None
        except HTTPException as exc:
            # A refund may arrive before its corresponding capture.
            if row.kind == "refund" and row.attempts < 8 and exc.status_code in (404, 409):
                row.reason = "awaiting_capture"
            else:
                row.status, row.reason = "review", "receipt_mismatch"
        except Exception:
            row.reason = "temporary_failure"
            if row.attempts >= 8:
                row.status = "review"
            logger.warning("Stars receipt processing deferred")
        if row.status == "pending":
            row.available_at = now + timedelta(seconds=min(3600, 15 * 2**row.attempts))
        else:
            row.completed_at = datetime.now(UTC)
        return True


async def receipt_loop() -> None:
    while True:
        try:
            processed = await process_one()
            pulse("receipts")
        except Exception:
            logger.warning("Stars receipt queue unavailable")
            processed = False
        await asyncio.sleep(0.2 if processed else 3)
