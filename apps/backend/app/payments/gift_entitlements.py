"""Gift publication grants, kept separate from the purchaser's financial order."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.invitations.models import Invitation
from app.payments.models import GiftCertificate, PaymentOrder


async def gift_base(db: AsyncSession, invitation_id: UUID) -> tuple[PaymentOrder, datetime] | None:
    result = (
        await db.execute(
            select(PaymentOrder, GiftCertificate.redeemed_at)
            .join(GiftCertificate, GiftCertificate.order_id == PaymentOrder.id)
            .where(
                GiftCertificate.redeemed_invitation_id == invitation_id,
                PaymentOrder.status == "succeeded",
                PaymentOrder.benefits_revoked.is_(False),
            )
        )
    ).one_or_none()
    if result is None:
        return None
    order, redeemed_at = result
    return (order, redeemed_at) if redeemed_at is not None else None


async def revoke_gift(db: AsyncSession, order: PaymentOrder) -> None:
    # Gift operations lock order -> certificate -> redeemed invitation.
    order.benefits_revoked = True
    certificate = await db.get(GiftCertificate, order.id, with_for_update=True)
    if certificate is None:
        return
    certificate.code_hash = None
    if certificate.redeemed_invitation_id is not None:
        invitation = await db.get(
            Invitation, certificate.redeemed_invitation_id, with_for_update=True
        )
        if invitation is not None and invitation.status == "published":
            invitation.status = "revoked"
            invitation.revision += 1
