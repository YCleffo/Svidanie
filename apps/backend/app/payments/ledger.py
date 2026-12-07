from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.invitations.models import Invitation
from app.payments.addons import revoke_addon
from app.payments.contracts import ProviderPayment
from app.payments.gift_entitlements import revoke_gift
from app.payments.models import FinanceEvent, PaymentOrder
from app.payments.provider import matches


def refund_total(order: PaymentOrder, data: ProviderPayment) -> int:
    if data.refunded_amount is None:
        return 0
    try:
        value = Decimal(data.refunded_amount.value) * 100
        if (
            data.refunded_amount.currency != "RUB"
            or not value.is_finite()
            or value != value.to_integral_value()
            or not 0 <= value <= order.amount_minor
        ):
            raise ValueError
        return int(value)
    except (InvalidOperation, ValueError, OverflowError) as exc:
        raise HTTPException(409, "Invalid refund amount") from exc


def capture(db: AsyncSession, order: PaymentOrder, source: str = "verified") -> None:
    # Caller holds the order lock and has verified the provider response.
    db.add(
        FinanceEvent(
            id=uuid4(),
            order_id=order.id,
            kind="capture",
            mode=order.mode,
            amount_minor=order.amount_minor,
            cumulative_minor=order.amount_minor,
            source=source,
            created_at=order.updated_at,
        )
    )


async def recorded_refunds(db: AsyncSession, order: PaymentOrder) -> int:
    return (
        await db.scalar(
            select(func.coalesce(func.sum(FinanceEvent.amount_minor), 0)).where(
                FinanceEvent.order_id == order.id, FinanceEvent.kind == "refund"
            )
        )
        or 0
    )


async def record_refund(
    db: AsyncSession, order: PaymentOrder, invitation: Invitation | None, total: int, source: str
) -> int:
    previous = await recorded_refunds(db, order)
    if total < previous or total > order.amount_minor:
        raise HTTPException(409, "Refund total mismatch")
    if total > previous:
        db.add(
            FinanceEvent(
                id=uuid4(),
                order_id=order.id,
                kind="refund",
                mode=order.mode,
                amount_minor=total - previous,
                cumulative_minor=total,
                source=source,
                created_at=datetime.now(UTC),
            )
        )
    if total == order.amount_minor and total > previous:
        if order.product == "gift_certificate":
            await revoke_gift(db, order)
        elif order.product == "publication":
            order.benefits_revoked = True
            if (
                order.status == "succeeded"
                and invitation is not None
                and invitation.status == "published"
            ):
                invitation.status = "revoked"
                invitation.revision += 1
        else:
            await revoke_addon(db, order, invitation)
    # A fully refunded payment that never granted benefits must release its
    # draft/add-on reservation. Successful publications keep their history.
    if total == order.amount_minor and order.benefits_revoked and order.status != "succeeded":
        order.status, order.confirmation_url = "canceled", None
    return total


async def reconcile_paid(
    db: AsyncSession, order: PaymentOrder, invitation: Invitation | None, data: ProviderPayment
) -> int:
    if not matches(order, data) or data.status != "succeeded" or not data.paid:
        raise HTTPException(409, "Payment verification mismatch")
    total = refund_total(order, data)
    existing = await db.scalar(
        select(FinanceEvent.id).where(
            FinanceEvent.order_id == order.id, FinanceEvent.kind == "capture"
        )
    )
    if existing is None:
        # Historical review orders have no reliable payment timestamp.
        db.add(
            FinanceEvent(
                id=uuid4(),
                order_id=order.id,
                kind="capture",
                mode=order.mode,
                amount_minor=order.amount_minor,
                cumulative_minor=order.amount_minor,
                source="observed",
                created_at=datetime.now(UTC),
            )
        )
    return await record_refund(db, order, invitation, total, "verified")
