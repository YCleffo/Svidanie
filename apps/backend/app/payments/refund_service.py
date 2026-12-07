"""Durable full-refund workflow for the YooKassa test shop only."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.config import Settings
from app.invitations.models import Invitation
from app.payments.credentials import runtime_config
from app.payments.ledger import reconcile_paid, recorded_refunds, refund_total
from app.payments.models import PaymentOrder, RefundOperation
from app.payments.provider import ProviderUnavailable, call, configured_mode, matches
from app.payments.refund_provider import create_test_refund, fetch_refund, matches_refund

router = APIRouter(prefix="/api/admin/finance", tags=["finance"])


class Confirm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]


class OperationView(BaseModel):
    id: UUID
    status: str
    provider_id: UUID | None
    refunded_minor: int


async def require_test() -> None:
    config = await runtime_config()
    if not config.payment_test_refunds_enabled or configured_mode(config) != "yookassa_test":
        raise HTTPException(404, "Test refunds unavailable")


async def locked_order(db: AsyncSession, order_id: UUID) -> tuple[PaymentOrder, Invitation | None]:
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
    if order is None:
        raise HTTPException(404, "Order not found")
    return order, invitation


def check_order(config: Settings, order: PaymentOrder) -> None:
    if (
        order.mode != "yookassa_test"
        or order.shop_id != config.yookassa_shop_id
        or order.provider_id is None
        or order.status != "succeeded"
    ):
        raise HTTPException(409, "Test payment not refundable")


async def operation(db: AsyncSession, order_id: UUID) -> RefundOperation | None:
    return await db.scalar(
        select(RefundOperation).where(RefundOperation.order_id == order_id).with_for_update()
    )


async def prepare(order_id: UUID, actor: Actor) -> None:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        order, _ = await locked_order(db, order_id)
        config = await runtime_config(db)
        check_order(config, order)
        if await operation(db, order_id) is None:
            if await recorded_refunds(db, order) != 0:
                raise HTTPException(409, "Payment already refunded")
            row = RefundOperation(
                id=uuid4(), order_id=order_id, status="creating", created_at=datetime.now(UTC)
            )
            db.add(row)
            record(db, actor, "finance.test_refund_requested", str(order_id), str(row.id))


async def advance(order_id: UUID, actor: Actor | None) -> OperationView:
    # The intent has already committed; a timeout never changes its idempotency key.
    async with sessions() as db, db.begin():
        if actor is not None:
            await verify_actor(db, actor)
        order, invitation = await locked_order(db, order_id)
        config = await runtime_config(db)
        check_order(config, order)
        row = await operation(db, order_id)
        if row is None:
            raise HTTPException(409, "Refund intent missing")
        if actor is None and (row.provider_id is None or row.status != "pending"):
            raise HTTPException(409, "Only an existing provider refund may be polled automatically")
        total = await recorded_refunds(db, order)
        if row.status in ("succeeded", "canceled", "review"):
            return OperationView(
                id=row.id, status=row.status, provider_id=row.provider_id, refunded_minor=total
            )
        payment = await call("GET", order, order.provider_id, config=config)
        if not matches(order, payment) or payment.status != "succeeded" or not payment.paid:
            raise HTTPException(409, "Payment verification mismatch")
        observed = refund_total(order, payment)
        if observed < total:
            raise HTTPException(503, "Provider refund total is stale")
        if row.provider_id is None and observed:
            # Could be a previously accepted request with a lost response, or an
            # out-of-band refund. Never create another operation in this case.
            total = await reconcile_paid(db, order, invitation, payment)
            row.status = "review"
        elif row.provider_id is None and datetime.now(UTC) - row.created_at >= timedelta(hours=23):
            row.status = "review"
        else:
            data = (
                await fetch_refund(row.provider_id, config=config)
                if row.provider_id
                else await create_test_refund(order, row.id, config=config)
            )
            if not matches_refund(data, order, order.amount_minor):
                row.status = "review"
            else:
                row.provider_id = data.id
                row.status = data.status
                if data.status == "succeeded":
                    # Ledger and access change only on authoritative payment GET.
                    # If its total lags, keep the known refund ID and poll it.
                    row.status = "pending"
                    if observed == order.amount_minor:
                        total = await reconcile_paid(db, order, invitation, payment)
                        row.status = "succeeded"
        return OperationView(
            id=row.id, status=row.status, provider_id=row.provider_id, refunded_minor=total
        )


@router.post("/orders/{order_id}/test-refund", dependencies=[Depends(same_origin)])
async def test_refund(order_id: UUID, payload: Confirm, actor: Actor) -> OperationView:
    await require_test()
    await prepare(order_id, actor)
    try:
        return await advance(order_id, actor)
    except ProviderUnavailable as exc:
        raise HTTPException(503, "Provider unavailable; retry the same refund operation") from exc


async def reconcile_refund_notification(refund_id: UUID, payment_id: UUID) -> None:
    # A notification is only a hint. Known payment, authenticated refund GET,
    # authenticated payment GET and cumulative ledger verification are required.
    async with sessions() as db, db.begin():
        order_id = await db.scalar(
            select(PaymentOrder.id).where(PaymentOrder.provider_id == payment_id)
        )
        if order_id is None:
            return
        order, invitation = await locked_order(db, order_id)
        config = await runtime_config(db)
        if (
            order.mode != configured_mode(config)
            or order.shop_id != config.yookassa_shop_id
            or order.status not in ("succeeded", "review")
        ):
            return
        data = await fetch_refund(refund_id, config=config)

        minor = Decimal(0)
        try:
            minor = Decimal(data.amount.value) * 100
            valid = (
                minor.is_finite()
                and minor == minor.to_integral_value()
                and 0 < minor <= order.amount_minor
            )
        except InvalidOperation:
            valid = False
        if not valid or data.status != "succeeded" or not matches_refund(data, order, int(minor)):
            raise HTTPException(409, "Refund verification mismatch")
        payment = await call("GET", order, payment_id, config=config)
        if refund_total(order, payment) < int(minor):
            raise HTTPException(503, "Refund total not yet confirmed")
        total = await reconcile_paid(db, order, invitation, payment)
        row = await operation(db, order.id)
        if row is not None and row.provider_id == data.id and total == order.amount_minor:
            row.status = "succeeded"
