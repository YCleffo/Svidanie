"""Paid invitation entitlements. Call mutation helpers under the invitation lock."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.invitations.models import Invitation
from app.payments.contracts import AddonProduct, AddonTariff
from app.payments.gift_entitlements import gift_base
from app.payments.models import PaymentOrder, Tariff

PRODUCTS: dict[AddonProduct, tuple[int, int, int]] = {
    "edit": (2, 0, 1),
    "extend30": (3, 30, 1),
    "extend90": (4, 90, 2),
    "extend365": (5, 365, 4),
}
UNSETTLED = ("creating", "pending", "review")


def addon_view(product: AddonProduct, row: Tariff) -> AddonTariff:
    _, days, credits = PRODUCTS[product]
    return AddonTariff(
        product=product,
        extension_days=days,
        edit_credits=credits,
        label=row.label,
        amount_minor=row.amount_minor,
        enabled=row.enabled,
        revision=row.revision,
    )


async def pending(db: AsyncSession, invitation_id: UUID) -> PaymentOrder | None:
    return await db.scalar(
        select(PaymentOrder)
        .where(PaymentOrder.invitation_id == invitation_id, PaymentOrder.status.in_(UNSETTLED))
        .limit(1)
    )


def credit_conditions():
    return (
        PaymentOrder.status == "succeeded",
        PaymentOrder.benefits_revoked.is_(False),
        PaymentOrder.credits_used < PaymentOrder.edit_credits,
    )


def eligible_credit(invitation_id: UUID):
    return (PaymentOrder.invitation_id == invitation_id, *credit_conditions())


async def payment_summaries(
    db: AsyncSession, invitation_ids: list[UUID]
) -> dict[UUID, tuple[int, bool]]:
    if not invitation_ids:
        return {}
    rows = await db.execute(
        select(
            PaymentOrder.invitation_id,
            func.coalesce(
                func.sum(PaymentOrder.edit_credits - PaymentOrder.credits_used).filter(
                    *credit_conditions()
                ),
                0,
            ),
            func.count().filter(PaymentOrder.status.in_(UNSETTLED)),
        )
        .where(PaymentOrder.invitation_id.in_(invitation_ids))
        .group_by(PaymentOrder.invitation_id)
    )
    return {
        invitation_id: (int(credits), bool(unsettled))
        for invitation_id, credits, unsettled in rows
        if invitation_id is not None
    }


async def available_credits(db: AsyncSession, invitation_id: UUID) -> int:
    return int(
        await db.scalar(
            select(
                func.coalesce(func.sum(PaymentOrder.edit_credits - PaymentOrder.credits_used), 0)
            ).where(*eligible_credit(invitation_id))
        )
        or 0
    )


async def consume_credit(db: AsyncSession, invitation: Invitation) -> None:
    if (
        invitation.status != "published"
        or not invitation.expires_at
        or invitation.expires_at <= datetime.now(UTC)
    ):
        raise HTTPException(409, "Active publication required")
    grant = await db.scalar(
        select(PaymentOrder)
        .where(*eligible_credit(invitation.id))
        .order_by(PaymentOrder.created_at, PaymentOrder.id)
        .limit(1)
        .with_for_update()
    )
    if grant is None:
        raise HTTPException(409, "Paid edit credit required")
    grant.credits_used += 1


def apply_addon(order: PaymentOrder, invitation: Invitation, now: datetime) -> bool:
    if invitation.status != "published" or invitation.expires_at is None or not invitation.token:
        return False
    if order.extension_days:
        invitation.expires_at = max(now, invitation.expires_at) + timedelta(
            days=order.extension_days
        )
    elif invitation.expires_at <= now:
        return False
    invitation.revision += 1
    return True


async def revoke_addon(
    db: AsyncSession, order: PaymentOrder, invitation: Invitation | None
) -> None:
    if order.benefits_revoked:
        return
    order.benefits_revoked = True
    if invitation is None or invitation.status != "published" or order.status != "succeeded":
        return
    if order.extension_days:
        # Replay the remaining paid timeline; a later renewal after a gap
        # starts at its own capture time, not at a refunded historical expiry.
        base = await db.scalar(
            select(PaymentOrder).where(
                PaymentOrder.invitation_id == invitation.id,
                PaymentOrder.product == "publication",
                PaymentOrder.status == "succeeded",
            )
        )
        grant_base = await gift_base(db, invitation.id) if base is None else None
        if base is not None or grant_base is not None:
            published_at = (
                base.updated_at
                if base is not None
                else grant_base[1]
                if grant_base is not None
                else None
            )
            assert published_at is not None
            expiry = published_at + timedelta(
                days=(base.extension_days or 30) if base is not None else 30
            )
            grants = await db.scalars(
                select(PaymentOrder)
                .where(
                    PaymentOrder.invitation_id == invitation.id,
                    PaymentOrder.product != "publication",
                    PaymentOrder.status == "succeeded",
                    PaymentOrder.benefits_revoked.is_(False),
                    PaymentOrder.extension_days > 0,
                    PaymentOrder.id != order.id,
                )
                .order_by(PaymentOrder.updated_at, PaymentOrder.id)
            )
            for grant in grants:
                expiry = max(expiry, grant.updated_at) + timedelta(days=grant.extension_days)
            invitation.expires_at = expiry
    invitation.revision += 1
