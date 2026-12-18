from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import sessions
from app.auth.security import new_token
from app.core.installation import telegram_settings
from app.identity.models import Creator
from app.identity.telegram_notifications import enqueue, schedule_expiry
from app.invitations.access import PUBLICATION_DAYS
from app.invitations.models import Invitation
from app.payments.addons import PRODUCTS, apply_addon, pending
from app.payments.contracts import Checkout, OrderView, PromoQuote, ProviderPayment
from app.payments.credentials import lock_configuration, runtime_config
from app.payments.gift_entitlements import gift_base
from app.payments.ledger import capture, record_refund, refund_total
from app.payments.models import FinanceEvent, PaymentOrder, Tariff
from app.payments.promos import discount_quote, scope_for
from app.payments.provider import ProviderUnavailable, call, configured_mode, matches, mock_payment
from app.payments.stars_models import StarsPayment, StarsTariff
from app.payments.stars_provider import STARS_MODE, invoice_payload
from app.payments.stars_service import enabled as stars_enabled
from app.payments.stars_service import refresh_invoice

ACTIVE = ("creating", "pending", "succeeded", "review")


def view(order: PaymentOrder) -> OrderView:
    return OrderView.model_validate(order, from_attributes=True)


async def active_order(db: AsyncSession, invitation_id: UUID) -> PaymentOrder | None:
    return await db.scalar(
        select(PaymentOrder).where(
            PaymentOrder.invitation_id == invitation_id,
            PaymentOrder.product == "publication",
            PaymentOrder.status.in_(ACTIVE),
        )
    )


async def guard_mutation(db: AsyncSession, invitation_id: UUID) -> None:
    row = await pending(db, invitation_id)
    if row:
        raise HTTPException(409, "Payment in progress")


async def has_capture(db: AsyncSession, order: PaymentOrder) -> bool:
    return (
        await db.scalar(
            select(FinanceEvent.id).where(
                FinanceEvent.order_id == order.id, FinanceEvent.kind == "capture"
            )
        )
        is not None
    )


async def apply(
    db: AsyncSession, order: PaymentOrder, invitation: Invitation | None, data: ProviderPayment
) -> None:
    if not matches(order, data):
        raise HTTPException(409, "Payment verification mismatch")
    if order.status in ("succeeded", "canceled") or (
        order.status == "review" and await has_capture(db, order)
    ):
        return
    order.provider_id = data.id
    order.updated_at = datetime.now(UTC)
    if data.status == "canceled":
        order.status, order.confirmation_url = "canceled", None
    elif data.status == "succeeded":
        if not data.paid:
            raise HTTPException(409, "Payment not confirmed")
        refunded = refund_total(order, data)
        capture(db, order)
        if refunded:
            await record_refund(db, order, invitation, refunded, "verified")
            if refunded < order.amount_minor:
                order.status, order.confirmation_url = "review", None
            return
        if order.product == "gift_certificate":
            order.status, order.confirmation_url = "succeeded", None
            return
        if (
            invitation is None
            or invitation.revision != order.invitation_revision
            or invitation.creator_id != order.creator_id
        ):
            order.status, order.confirmation_url = "review", None
            return
        if order.product == "publication":
            if invitation.status != "draft":
                order.status, order.confirmation_url = "review", None
                return
            invitation.status, invitation.token = "published", new_token()
            invitation.expires_at = order.updated_at + timedelta(
                days=order.extension_days or PUBLICATION_DAYS
            )
            invitation.revision += 1
        elif not apply_addon(order, invitation, order.updated_at):
            order.status, order.confirmation_url = "review", None
            return
        order.status, order.confirmation_url = "succeeded", None
        if order.mode == "yookassa_live":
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
        elif (
            order.mode == "mock"
            and order.product == "publication"
            and telegram_settings().bot_enabled
            and telegram_settings().deployment_mode == "local"
            and telegram_settings().payment_test_guard != "isolated-ci-only"
        ):
            await enqueue(
                db,
                order.creator_id,
                f"payment:{order.id}",
                "published_mock",
                invitation_id=invitation.id,
            )
    elif data.status == "pending":
        order.status = "pending"
        if data.confirmation and data.confirmation.confirmation_url:
            url = data.confirmation.confirmation_url
            if url.scheme != "https" or url.username or url.password:
                raise HTTPException(409, "Invalid checkout URL")
            order.confirmation_url = str(url)
    else:
        order.status, order.confirmation_url = "review", None


async def reconcile(
    order_id: UUID,
    owner_id: UUID | None = None,
    simulated: str | None = None,
    webhook_id: UUID | None = None,
) -> OrderView:
    async with sessions() as check:
        initial = await check.get(PaymentOrder, order_id)
        is_stars = initial is not None and initial.mode == STARS_MODE
    if is_stars:
        if simulated is not None or webhook_id is not None:
            raise HTTPException(409, "Invalid Stars reconciliation")
        return view(await refresh_invoice(order_id, owner_id))
    # Always lock invitation before order, matching checkout and invitation mutations.
    async with sessions() as db, db.begin():
        initial = await db.get(PaymentOrder, order_id)
        if initial is None or (owner_id is not None and initial.creator_id != owner_id):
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
        if simulated is not None and order.mode != "mock":
            raise HTTPException(409, "Only mock orders can be simulated")
        if webhook_id is not None and order.mode == "mock":
            raise HTTPException(409, "Mock orders cannot accept provider notifications")
        if order.status in ("succeeded", "canceled"):
            return view(order)
        if webhook_id is not None and order.provider_id not in (None, webhook_id):
            raise HTTPException(409, "Payment verification mismatch")
        if order.status == "review" and (
            not (order.provider_id or webhook_id) or await has_capture(db, order)
        ):
            return view(order)
        config = await runtime_config(db)
        if configured_mode(config) != order.mode:
            raise HTTPException(503, "Payment provider unavailable")
        try:
            if order.mode == "mock":
                if order.status == "review":
                    return view(order)
                data = mock_payment(order, simulated or "pending")
            elif order.provider_id or webhook_id:
                data = await call("GET", order, order.provider_id or webhook_id, config=config)
            elif datetime.now(UTC) - order.created_at >= timedelta(hours=23):
                order.status, order.updated_at = "review", datetime.now(UTC)
                return view(order)
            else:
                data = await call("POST", order, config=config)
            await apply(db, order, invitation, data)
        except ProviderUnavailable as exc:
            message = "Payment provider temporarily unavailable; retry same order"
            raise HTTPException(503, f"{message}: {exc}" if str(exc) else message) from exc
        return view(order)


async def checkout(payload: Checkout, owner_id: UUID, *, miniapp: bool) -> OrderView:
    async with sessions() as db, db.begin():
        await lock_configuration(db)
        order_id = await prepare_checkout(db, payload, owner_id, miniapp=miniapp)
    return await reconcile(order_id, owner_id)


async def prepare_checkout(
    db: AsyncSession, payload: Checkout, owner_id: UUID, *, miniapp: bool
) -> UUID:
    result = await prepare_order(db, payload, owner_id, miniapp=miniapp)
    assert isinstance(result, UUID)
    return result


async def preview_checkout(payload: Checkout, owner_id: UUID, *, miniapp: bool) -> PromoQuote:
    if payload.promo_code is None:
        raise HTTPException(422, "Promotion required")
    async with sessions() as db, db.begin():
        await lock_configuration(db)
        result = await prepare_order(db, payload, owner_id, miniapp=miniapp, quote_only=True)
        assert isinstance(result, PromoQuote)
        return result


async def prepare_order(
    db: AsyncSession, payload: Checkout, owner_id: UUID, *, miniapp: bool, quote_only: bool = False
) -> UUID | PromoQuote:
    config = await runtime_config(db)
    selected = configured_mode(config)
    if miniapp and selected != "mock":
        if not stars_enabled():
            raise HTTPException(403, "Telegram Stars checkout is not yet enabled")
        selected = "telegram_stars"
    if payload.currency != ("XTR" if selected == STARS_MODE else "RUB"):
        raise HTTPException(409, "Payment currency changed; reload the tariff")
    if selected == "disabled":
        raise HTTPException(503, "Payments unavailable")
    if selected == "yookassa_live" and not (payload.customer_contact or "").strip():
        raise HTTPException(
            422,
            [
                {
                    "loc": ["body", "customer_contact"],
                    "msg": "Укажите email для фискального чека",
                }
            ],
        )
    invitation = await db.scalar(
        select(Invitation)
        .where(Invitation.id == payload.invitation_id, Invitation.creator_id == owner_id)
        .with_for_update()
    )
    if invitation is None:
        raise HTTPException(404, "Invitation not found")
    if payload.product == "publication":
        existing = await active_order(db, invitation.id)
        tariff_id, days, credits = (
            (6, 90, 3) if payload.publication_tier == "premium" else (1, 0, 0)
        )
    else:
        tariff_id, days, credits = PRODUCTS[payload.product]
        existing = await db.scalar(
            select(PaymentOrder)
            .where(
                PaymentOrder.invitation_id == invitation.id,
                PaymentOrder.product == payload.product,
                PaymentOrder.invitation_revision == payload.revision,
                PaymentOrder.status.in_(ACTIVE),
            )
            .limit(1)
        )
    if existing is not None:
        if existing.publication_tier != payload.publication_tier:
            raise HTTPException(409, "Existing publication tier is fixed")
        if quote_only or (
            payload.promo_code is not None
            and (
                payload.promo_code != existing.promo_code
                or payload.expected_amount_minor != existing.amount_minor
            )
        ):
            raise HTTPException(409, "Existing payment price is fixed")
        if existing.mode != selected:
            raise HTTPException(409, "Payment mode changed")
        order_id = existing.id
    else:
        if invitation.revision != payload.revision:
            raise HTTPException(409, "Stale invitation")
        if await pending(db, invitation.id):
            raise HTTPException(409, "Payment in progress")
        if payload.product == "publication":
            if invitation.status != "draft":
                raise HTTPException(409, "Draft required")
        else:
            base = await active_order(db, invitation.id)
            if base is None:
                grant = await gift_base(db, invitation.id)
                base = grant[0] if grant else None
            if (
                invitation.status != "published"
                or invitation.expires_at is None
                or base is None
                or base.status != "succeeded"
                or base.benefits_revoked
                or (
                    base.mode != selected
                    and not (selected == STARS_MODE and base.mode == "yookassa_live")
                )
            ):
                raise HTTPException(409, "Eligible publication required")
            if not days and invitation.expires_at <= datetime.now(UTC):
                raise HTTPException(409, "Renew expired invitation first")
            if days and invitation.expires_at > datetime.now(UTC) + timedelta(days=365 * 5 - days):
                raise HTTPException(409, "Maximum renewal horizon is five years")
        price: Tariff | StarsTariff | None
        if selected == STARS_MODE:
            price = await db.scalar(
                select(StarsTariff)
                .where(
                    StarsTariff.product
                    == ("premium" if payload.publication_tier == "premium" else payload.product)
                )
                .with_for_update()
            )
        else:
            price = await db.scalar(select(Tariff).where(Tariff.id == tariff_id).with_for_update())
        if price is None or not price.enabled or price.revision != payload.tariff_revision:
            raise HTTPException(409, "Tariff changed or disabled")
        original = price.amount_xtr if isinstance(price, StarsTariff) else price.amount_minor
        quote = None
        if payload.promo_code is not None:
            quote = await discount_quote(
                db,
                payload.promo_code,
                owner_id,
                original,
                payload.currency,
                scope_for(
                    selected,
                    config.deployment_mode == "production",
                ),
            )
        if quote_only:
            assert quote is not None
            return quote
        if quote is not None and payload.expected_amount_minor != quote.amount_minor:
            raise HTTPException(409, "Discount changed; request a new quote")
        now = datetime.now(UTC)
        order_id = uuid4()
        db.add(
            PaymentOrder(
                id=order_id,
                invitation_id=invitation.id,
                creator_id=owner_id,
                invitation_revision=invitation.revision,
                product=payload.product,
                publication_tier=payload.publication_tier,
                extension_days=days,
                edit_credits=credits,
                amount_minor=quote.amount_minor if quote is not None else original,
                promo_code=quote.code if quote is not None else None,
                original_amount_minor=original if quote is not None else None,
                label=price.label,
                mode=selected,
                shop_id="telegram"
                if selected == STARS_MODE
                else ("mock" if selected == "mock" else config.yookassa_shop_id),
                return_url=config.payment_return_origin.rstrip("/")
                + f"/account?paid_order={order_id}",
                customer_contact=payload.customer_contact,
                status="creating",
                created_at=now,
                updated_at=now,
            )
        )
        if selected == STARS_MODE:
            creator = await db.get(Creator, owner_id)
            if creator is None:
                raise HTTPException(401, "Creator not found")
            if creator.telegram_id is None:
                raise HTTPException(409, "Telegram account required")
            await db.flush()
            db.add(
                StarsPayment(
                    order_id=order_id,
                    telegram_user_id=creator.telegram_id,
                    invoice_payload=invoice_payload(order_id),
                )
            )
    return order_id
