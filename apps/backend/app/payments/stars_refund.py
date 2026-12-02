"""Explicit administrative Stars refunds with a durable one-shot intent."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from aiogram import Bot
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.config import settings
from app.payments.ledger import recorded_refunds
from app.payments.models import RefundOperation
from app.payments.stars_service import enabled, locked_payment, refund_confirmed

router = APIRouter(prefix="/api/admin/finance", tags=["stars"])


class Confirm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]


class StarsRefundView(BaseModel):
    status: str
    refunded_xtr: int


@router.post("/orders/{order_id}/stars-refund", dependencies=[Depends(same_origin)])
async def refund(order_id: UUID, payload: Confirm, actor: Actor) -> StarsRefundView:
    if not payload.confirm or not enabled() or not settings.telegram_stars_refunds_enabled:
        raise HTTPException(409, "Stars refunds disabled")
    # Commit the attempt before the network call. A lost response is ambiguous:
    # never send another refund automatically. A trusted refund update can settle it.
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        order, _, payment = await locked_payment(db, order_id)
        if not payment.charge_id or payment.paid_at is None:
            raise HTTPException(409, "Payment not confirmed")
        existing = await db.scalar(
            select(RefundOperation).where(RefundOperation.order_id == order_id).with_for_update()
        )
        total = await recorded_refunds(db, order)
        if payment.refunded_at is not None:
            return StarsRefundView(status="succeeded", refunded_xtr=total)
        if existing is not None:
            return StarsRefundView(status=existing.status, refunded_xtr=total)
        db.add(
            RefundOperation(
                id=uuid4(), order_id=order.id, status="review", created_at=datetime.now(UTC)
            )
        )
        user_id, charge_id = payment.telegram_user_id, payment.charge_id
        record(db, actor, "stars.refund.requested", str(order.id))
    try:
        async with Bot(settings.telegram_bot_token) as bot:
            confirmed = await bot.refund_star_payment(
                user_id=user_id, telegram_payment_charge_id=charge_id, request_timeout=12
            )
    except Exception:
        raise HTTPException(
            503, "Refund outcome uncertain; manual reconciliation required"
        ) from None
    if not confirmed:
        raise HTTPException(503, "Refund not confirmed; manual reconciliation required")
    async with sessions() as db, db.begin():
        order, invitation, payment = await locked_payment(db, order_id)
        total = await refund_confirmed(db, order, invitation, payment)
        return StarsRefundView(status="succeeded", refunded_xtr=total)
