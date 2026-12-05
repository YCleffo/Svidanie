"""Review queue health without exposing payer identifiers or raw receipts."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.identity.telegram_notifications import TelegramNotification
from app.payments.stars_receipts import StarsReceipt

router = APIRouter(prefix="/api/admin/operations", tags=["administration"])


class ReceiptView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    kind: str
    currency: str
    amount: int
    status: str
    attempts: int
    reason: str | None
    created_at: datetime


class QueueView(BaseModel):
    receipts: dict[str, int]
    notifications: dict[str, int]
    review: list[ReceiptView]


@router.get("/queues")
async def queues(
    _: Actor,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QueueView:
    async with sessions() as db:
        receipts = dict(
            (
                await db.execute(
                    select(StarsReceipt.status, func.count()).group_by(StarsReceipt.status)
                )
            ).all()
        )
        outcome = func.coalesce(TelegramNotification.outcome, "pending")
        notifications = dict(
            (await db.execute(select(outcome, func.count()).group_by(outcome))).all()
        )
        rows = await db.scalars(
            select(StarsReceipt)
            .where(StarsReceipt.status == "review")
            .order_by(StarsReceipt.created_at.desc(), StarsReceipt.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return QueueView(
            receipts=receipts,
            notifications=notifications,
            review=[ReceiptView.model_validate(row) for row in rows],
        )


@router.post("/receipts/{receipt_id}/retry", dependencies=[Depends(same_origin)])
async def retry(receipt_id: UUID, actor: Actor) -> ReceiptView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(
            select(StarsReceipt).where(StarsReceipt.id == receipt_id).with_for_update()
        )
        if row is None:
            raise HTTPException(404, "Receipt not found")
        if row.status != "review" or row.reason not in ("temporary_failure", "awaiting_capture"):
            raise HTTPException(409, "Receipt requires manual financial investigation")
        row.status, row.attempts, row.completed_at = "pending", 0, None
        row.available_at = datetime.now(UTC)
        row.reason = None
        record(db, actor, "stars.receipt.retry", str(row.id))
        return ReceiptView.model_validate(row)
