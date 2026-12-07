from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.invitations.models import Invitation
from app.payments.contracts import AdminOrder
from app.payments.credentials import runtime_config
from app.payments.ledger import reconcile_paid, record_refund, recorded_refunds
from app.payments.models import FinanceEvent, PaymentOrder
from app.payments.provider import ProviderUnavailable, call, configured_mode, runtime_mode
from app.payments.refund_service import locked_order
from app.payments.service import apply as apply_payment
from app.payments.service import has_capture

router = APIRouter(prefix="/api/admin/finance", tags=["finance"])


class EventView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    order_id: UUID
    kind: str
    mode: str
    amount_minor: int
    cumulative_minor: int
    source: str
    created_at: datetime


class EventPage(BaseModel):
    items: list[EventView]
    total: int


class RefundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]


class RecoveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider_id: UUID
    confirm: Literal[True]


class RefundView(BaseModel):
    order_id: UUID
    refunded_minor: int


@router.get("/events")
async def events(
    _: Actor,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
    order_id: UUID | None = None,
) -> EventPage:
    async with sessions() as db:
        query = select(FinanceEvent)
        if order_id is not None:
            query = query.where(FinanceEvent.order_id == order_id)
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = await db.scalars(
            query.order_by(FinanceEvent.created_at.desc(), FinanceEvent.id)
            .limit(limit)
            .offset(offset)
        )
        return EventPage(items=[EventView.model_validate(row) for row in rows], total=total)


@router.post("/orders/{order_id}/refund", dependencies=[Depends(same_origin)])
async def refund(order_id: UUID, payload: RefundRequest, actor: Actor) -> RefundView:
    # Only guarded mock payments. No outbound money-moving call is implemented.
    if not payload.confirm or await runtime_mode() != "mock":
        raise HTTPException(409, "Only isolated mock refunds are enabled")
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        initial = await db.get(PaymentOrder, order_id)
        if initial is None:
            raise HTTPException(404, "Order not found")
        invitation = await db.scalar(
            select(Invitation).where(Invitation.id == initial.invitation_id).with_for_update()
        )
        order = await db.scalar(
            select(PaymentOrder)
            .where(PaymentOrder.id == order_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if order is None or order.mode != "mock" or order.status != "succeeded":
            raise HTTPException(409, "Order not refundable")
        previous = await recorded_refunds(db, order)
        total = await record_refund(db, order, invitation, order.amount_minor, "mock")
        if total > previous:
            record(
                db, actor, "finance.mock_refund", str(order.id), f"amount_minor={total - previous}"
            )
        return RefundView(order_id=order.id, refunded_minor=total)


@router.post("/orders/{order_id}/recover", dependencies=[Depends(same_origin)])
async def recover(order_id: UUID, payload: RecoveryRequest, actor: Actor) -> AdminOrder:
    """Bind an existing provider payment after a lost response. Never creates a payment."""
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        order, invitation = await locked_order(db, order_id)
        if order.mode not in ("yookassa_test", "yookassa_live") or order.provider_id not in (
            None,
            payload.provider_id,
        ):
            raise HTTPException(409, "Payment verification mismatch")
        if order.status == "succeeded" and order.provider_id == payload.provider_id:
            return AdminOrder.model_validate(order, from_attributes=True)
        if order.status not in ("creating", "pending", "review") or await has_capture(db, order):
            raise HTTPException(409, "Order requires financial reconciliation")
        config = await runtime_config(db)
        try:
            data = await call("GET", order, payload.provider_id, config=config)
        except ProviderUnavailable as exc:
            raise HTTPException(503, "Provider unavailable") from exc
        await apply_payment(db, order, invitation, data)
        record(db, actor, "finance.payment_recovered", str(order.id), f"status={order.status}")
        await db.flush()
        return AdminOrder.model_validate(order, from_attributes=True)


@router.post("/orders/{order_id}/reconcile", dependencies=[Depends(same_origin)])
async def reconcile(order_id: UUID, actor: Actor) -> RefundView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        initial = await db.get(PaymentOrder, order_id)
        if initial is None:
            raise HTTPException(404, "Order not found")
        invitation = await db.scalar(
            select(Invitation).where(Invitation.id == initial.invitation_id).with_for_update()
        )
        order = await db.scalar(
            select(PaymentOrder)
            .where(PaymentOrder.id == order_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if order is None or order.status not in ("succeeded", "review"):
            raise HTTPException(409, "Order not settled")
        if order.mode == "telegram_stars":
            return RefundView(order_id=order.id, refunded_minor=await recorded_refunds(db, order))
        config = await runtime_config(db)
        if order.mode == "mock" and configured_mode(config) == "mock":
            return RefundView(order_id=order.id, refunded_minor=await recorded_refunds(db, order))
        if order.mode not in ("yookassa_test", "yookassa_live") or order.provider_id is None:
            raise HTTPException(409, "Provider payment unavailable")
        try:
            data = await call("GET", order, order.provider_id, config=config)
        except ProviderUnavailable as exc:
            raise HTTPException(503, "Provider unavailable") from exc
        total = await reconcile_paid(db, order, invitation, data)
        record(db, actor, "finance.reconciled", str(order.id), f"refunded_minor={total}")
        return RefundView(order_id=order.id, refunded_minor=total)
