"""Stars settlement; only trusted Telegram bot updates deliver benefits."""

import asyncio
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import sessions
from app.auth.security import new_token
from app.config import settings
from app.core.telegram import make_bot
from app.core.telegram_test import manual_test_environment
from app.identity.models import Creator
from app.identity.telegram_notifications import enqueue, schedule_expiry
from app.invitations.access import PUBLICATION_DAYS
from app.invitations.models import Invitation
from app.payments.addons import apply_addon
from app.payments.ledger import capture, record_refund, recorded_refunds
from app.payments.models import PaymentOrder, RefundOperation
from app.payments.refund_service import locked_order
from app.payments.stars_models import StarsPayment
from app.payments.stars_provider import (
    INVOICE_PAYLOAD_PREFIX,
    STARS_MODE,
    create_invoice,
    invoice_payload,
    matches_payment,
)

INVOICE_TTL = timedelta(minutes=30)


def enabled() -> bool:
    return bool(
        settings.telegram_stars_enabled
        and settings.bot_enabled
        and settings.telegram_auth_enabled
        and settings.telegram_bot_token
        and settings.telegram_bot_token != "synthetic-test-token"
        and settings.telegram_bot_username
        and settings.auth_cookie_secure
        and (
            (settings.deployment_mode == "production" and not settings.telegram_api_test)
            or (settings.telegram_api_test and manual_test_environment(settings))
        )
    )


def order_from_payload(payload: str) -> UUID:
    try:
        order_id = UUID(hex=payload.removeprefix(INVOICE_PAYLOAD_PREFIX))
        if payload == invoice_payload(order_id):
            return order_id
    except ValueError:
        pass
    raise HTTPException(404, "Unknown Stars invoice")


async def locked_payment(
    db: AsyncSession, order_id: UUID
) -> tuple[PaymentOrder, Invitation | None, StarsPayment]:
    order, invitation = await locked_order(db, order_id)
    payment = await db.scalar(
        select(StarsPayment).where(StarsPayment.order_id == order_id).with_for_update()
    )
    if order.mode != STARS_MODE or payment is None:
        raise HTTPException(404, "Stars order not found")
    return order, invitation, payment


def eligible(order: PaymentOrder, invitation: Invitation | None, now: datetime) -> bool:
    if order.product == "gift_certificate":
        return order.invitation_id is None and not order.benefits_revoked
    if (
        invitation is None
        or invitation.creator_id != order.creator_id
        or invitation.revision != order.invitation_revision
    ):
        return False
    if order.product == "publication":
        return invitation.status == "draft"
    return (
        invitation.status == "published"
        and invitation.token is not None
        and invitation.expires_at is not None
        and (order.extension_days > 0 or invitation.expires_at > now)
    )


async def refresh_invoice(order_id: UUID, owner_id: UUID | None = None) -> PaymentOrder:
    async with sessions() as db, db.begin():
        order, invitation, payment = await locked_payment(db, order_id)
        if owner_id is not None and order.creator_id != owner_id:
            raise HTTPException(404, "Order not found")
        if order.status not in ("creating", "pending"):
            return order
        now = datetime.now(UTC)
        if payment.precheckout_id is not None:
            if payment.accepted_at and now - payment.accepted_at >= INVOICE_TTL:
                order.status, order.confirmation_url = "review", None
                order.updated_at = now
            return order
        if now - order.created_at >= INVOICE_TTL or not eligible(order, invitation, now):
            order.status, order.confirmation_url = "canceled", None
            order.updated_at = now
            return order
        if order.confirmation_url:
            return order
        if not enabled():
            raise HTTPException(503, "Stars checkout unavailable")
        try:
            async with asyncio.timeout(12), make_bot() as bot:
                url = await create_invoice(bot, order, payment)
            parsed = urlsplit(url)
            if (
                parsed.scheme != "https"
                or parsed.netloc != "t.me"
                or not parsed.path.startswith(("/$", "/invoice/"))
            ):
                raise ValueError("Invalid invoice URL")
        except Exception:
            raise HTTPException(503, "Stars invoice unavailable; retry same order") from None
        order.confirmation_url = url
        order.status = "pending"
        order.updated_at = now
        return order


async def precheckout(
    *, query_id: str, user_id: int, payload: str, currency: str, amount: int
) -> bool:
    if not enabled() or not query_id or len(query_id) > 128:
        return False
    try:
        async with sessions() as db, db.begin():
            order, invitation, payment = await locked_payment(db, order_from_payload(payload))
            now = datetime.now(UTC)
            if not matches_payment(
                order,
                payment,
                user_id=user_id,
                payload=payload,
                currency=currency,
                total_amount=amount,
            ):
                return False
            if (
                order.status != "pending"
                or payment.paid_at is not None
                or now - order.created_at >= INVOICE_TTL
                or not eligible(order, invitation, now)
            ):
                return False
            if payment.precheckout_id is not None:
                return payment.precheckout_id == query_id
            payment.precheckout_id = query_id
            payment.accepted_at = now
            return True
    except HTTPException:
        return False


async def settle(*, user_id: int, payload: str, currency: str, amount: int, charge_id: str) -> bool:
    if not charge_id or len(charge_id) > 255:
        raise HTTPException(409, "Invalid Stars charge")
    async with sessions() as db, db.begin():
        order, invitation, payment = await locked_payment(db, order_from_payload(payload))
        if not matches_payment(
            order, payment, user_id=user_id, payload=payload, currency=currency, total_amount=amount
        ):
            raise HTTPException(409, "Stars receipt mismatch")
        if payment.charge_id:
            if payment.charge_id != charge_id:
                raise HTTPException(409, "Unexpected second Stars charge; manual review required")
            return order.status == "succeeded" and not order.benefits_revoked
        if order.status == "succeeded":
            raise HTTPException(409, "Inconsistent Stars order")
        now = datetime.now(UTC)
        payment.charge_id, payment.paid_at = charge_id, now
        order.updated_at = now
        order.confirmation_url = None
        capture(db, order, "telegram")
        if (
            order.status not in ("pending", "review")
            or payment.precheckout_id is None
            or not eligible(order, invitation, now)
        ):
            order.status = "review"
            return False
        if order.product == "gift_certificate":
            order.status = "succeeded"
            return True
        assert invitation is not None
        if order.product == "publication":
            invitation.status, invitation.token = "published", new_token()
            invitation.expires_at = now + timedelta(days=order.extension_days or PUBLICATION_DAYS)
            invitation.revision += 1
        elif not apply_addon(order, invitation, now):
            order.status = "review"
            return False
        order.status = "succeeded"
        kind = (
            "published"
            if order.product == "publication"
            else ("extended" if order.extension_days else "edit")
        )
        await enqueue(
            db, order.creator_id, f"payment:{order.id}", kind, invitation_id=invitation.id
        )
        if invitation.expires_at and (order.product == "publication" or order.extension_days):
            await schedule_expiry(db, order.creator_id, invitation.id, invitation.expires_at)
        return True


async def refund_confirmed(
    db: AsyncSession, order: PaymentOrder, invitation: Invitation | None, payment: StarsPayment
) -> int:
    if not payment.charge_id or payment.paid_at is None:
        raise HTTPException(409, "Stars payment not confirmed")
    if payment.refunded_at is None:
        total = await record_refund(
            db,
            order,
            invitation if order.status == "succeeded" else None,
            order.amount_minor,
            "telegram",
        )
        payment.refunded_at = datetime.now(UTC)

        if await db.get(Creator, order.creator_id) is not None:
            await enqueue(db, order.creator_id, f"stars-refund:{order.id}", "stars_refund")
    else:
        total = await recorded_refunds(db, order)
    operation = await db.scalar(
        select(RefundOperation).where(RefundOperation.order_id == order.id).with_for_update()
    )
    if operation is not None:
        operation.status = "succeeded"
    return total


async def refund_update(*, payload: str, currency: str, amount: int, charge_id: str) -> int:
    async with sessions() as db, db.begin():
        order, invitation, payment = await locked_payment(db, order_from_payload(payload))
        if charge_id != payment.charge_id or not matches_payment(
            order,
            payment,
            user_id=payment.telegram_user_id,
            payload=payload,
            currency=currency,
            total_amount=amount,
        ):
            raise HTTPException(409, "Stars refund receipt mismatch")
        return await refund_confirmed(db, order, invitation, payment)
