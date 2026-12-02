from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.auth.security import new_token
from app.config import settings
from app.identity.models import Creator
from app.identity.router import CreatorView, me
from app.identity.telegram_notifications import enqueue, schedule_expiry
from app.invitations.access import PUBLICATION_DAYS
from app.invitations.models import Invitation
from app.payments.addons import PRODUCTS, addon_view, apply_addon, pending
from app.payments.contracts import (
    AddonProduct,
    AddonTariff,
    AdminOrder,
    AdminOrderPage,
    Checkout,
    MockResult,
    Mode,
    OrderStatus,
    OrderView,
    PaymentConfig,
    ProviderPayment,
    TariffView,
    Webhook,
)
from app.payments.ledger import capture, record_refund, refund_total
from app.payments.models import PaymentOrder, Tariff
from app.payments.provider import ProviderUnavailable, call, matches, mock_payment, mode
from app.payments.refund_service import reconcile_refund_notification
from app.payments.stars_models import StarsPayment, StarsTariff
from app.payments.stars_provider import STARS_MODE, invoice_payload
from app.payments.stars_service import enabled as stars_enabled
from app.payments.stars_service import refresh_invoice

router = APIRouter(prefix="/api", tags=["payments"])
Owner = Annotated[CreatorView, Depends(me)]
Admin = Annotated[AccountView, Depends(current_account)]
ACTIVE = ("creating", "pending", "succeeded", "review")


def view(order: PaymentOrder) -> OrderView:
    return OrderView.model_validate(order, from_attributes=True)


async def tariff(db: AsyncSession, lock: bool = False) -> Tariff:
    stmt = select(Tariff).where(Tariff.id == 1)
    row = await db.scalar(stmt.with_for_update() if lock else stmt)
    if row is None:
        raise HTTPException(503, "Tariff unavailable")
    return row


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


async def apply(
    db: AsyncSession, order: PaymentOrder, invitation: Invitation | None, data: ProviderPayment
) -> None:
    if not matches(order, data):
        raise HTTPException(409, "Payment verification mismatch")
    if order.status in ("succeeded", "canceled", "review"):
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
            order.status, order.confirmation_url = "review", None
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
            invitation.expires_at = order.updated_at + timedelta(days=PUBLICATION_DAYS)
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
        if order.status in ("succeeded", "canceled", "review"):
            return view(order)
        if mode() != order.mode:
            raise HTTPException(503, "Payment provider unavailable")
        try:
            if order.mode == "mock":
                data = mock_payment(order, simulated or "pending")
            elif order.provider_id or webhook_id:
                data = await call("GET", order, order.provider_id or webhook_id)
            elif datetime.now(UTC) - order.created_at >= timedelta(hours=23):
                order.status, order.updated_at = "review", datetime.now(UTC)
                return view(order)
            else:
                data = await call("POST", order)
            await apply(db, order, invitation, data)
        except ProviderUnavailable as exc:
            raise HTTPException(
                503, "Payment provider temporarily unavailable; retry same order"
            ) from exc
        return view(order)


@router.get("/payments/config")
async def config() -> PaymentConfig:
    async with sessions() as db:
        row = await tariff(db)
        selected = mode()
        addons: list[AddonTariff] = []
        for product, (tariff_id, _, _) in PRODUCTS.items():
            addon = await db.get(Tariff, tariff_id)
            if addon is not None:
                addons.append(addon_view(product, addon))
        return PaymentConfig(
            addons=addons,
            mode=selected,
            tariff=TariffView.model_validate(row, from_attributes=True),
            available=selected != "disabled" and row.enabled,
            test_refunds_available=selected == "yookassa_test"
            and settings.payment_test_refunds_enabled,
        )


@router.post("/payments/checkout", dependencies=[Depends(same_origin)])
async def checkout(payload: Checkout, owner: Owner) -> OrderView:
    selected = mode()
    if owner.miniapp and selected != "mock":
        if not stars_enabled():
            raise HTTPException(403, "Telegram Stars checkout is not yet enabled")
        selected = "telegram_stars"
    if payload.currency != ("XTR" if selected == STARS_MODE else "RUB"):
        raise HTTPException(409, "Payment currency changed; reload the tariff")
    if selected == "disabled":
        raise HTTPException(503, "Payments unavailable")
    async with sessions() as db, db.begin():
        invitation = await db.scalar(
            select(Invitation)
            .where(Invitation.id == payload.invitation_id, Invitation.creator_id == owner.id)
            .with_for_update()
        )
        if invitation is None:
            raise HTTPException(404, "Invitation not found")
        if payload.product == "publication":
            existing = await active_order(db, invitation.id)
            tariff_id, days, credits = 1, 0, 0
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
                if days and invitation.expires_at > datetime.now(UTC) + timedelta(
                    days=365 * 5 - days
                ):
                    raise HTTPException(409, "Maximum renewal horizon is five years")
            price: Tariff | StarsTariff | None
            if selected == STARS_MODE:
                price = await db.scalar(
                    select(StarsTariff)
                    .where(StarsTariff.product == payload.product)
                    .with_for_update()
                )
            else:
                price = await db.scalar(
                    select(Tariff).where(Tariff.id == tariff_id).with_for_update()
                )
            if price is None or not price.enabled or price.revision != payload.tariff_revision:
                raise HTTPException(409, "Tariff changed or disabled")
            now = datetime.now(UTC)
            order_id = uuid4()
            db.add(
                PaymentOrder(
                    id=order_id,
                    invitation_id=invitation.id,
                    creator_id=owner.id,
                    invitation_revision=invitation.revision,
                    product=payload.product,
                    extension_days=days,
                    edit_credits=credits,
                    amount_minor=price.amount_xtr
                    if isinstance(price, StarsTariff)
                    else price.amount_minor,
                    label=price.label,
                    mode=selected,
                    shop_id="telegram"
                    if selected == STARS_MODE
                    else ("mock" if selected == "mock" else settings.yookassa_shop_id),
                    return_url=settings.payment_return_origin.rstrip("/") + "/account",
                    status="creating",
                    created_at=now,
                    updated_at=now,
                )
            )
            if selected == STARS_MODE:
                creator = await db.get(Creator, owner.id)
                if creator is None:
                    raise HTTPException(401, "Creator not found")
                await db.flush()
                db.add(
                    StarsPayment(
                        order_id=order_id,
                        telegram_user_id=creator.telegram_id,
                        invoice_payload=invoice_payload(order_id),
                    )
                )
    # Durable idempotency key exists before contacting provider.
    return await reconcile(order_id, owner.id)


@router.get("/payments/orders")
async def orders(owner: Owner) -> list[OrderView]:
    async with sessions() as db:
        rows = await db.scalars(
            select(PaymentOrder)
            .where(PaymentOrder.creator_id == owner.id)
            .order_by(
                case((PaymentOrder.status.in_(("creating", "pending", "review")), 0), else_=1),
                PaymentOrder.created_at.desc(),
            )
            .limit(100)
        )
        return [view(row) for row in rows]


@router.post("/payments/orders/{order_id}/refresh", dependencies=[Depends(same_origin)])
async def refresh(order_id: UUID, owner: Owner) -> OrderView:
    return await reconcile(order_id, owner.id)


@router.post("/payments/orders/{order_id}/mock", dependencies=[Depends(same_origin)])
async def simulate(order_id: UUID, payload: MockResult, owner: Owner) -> OrderView:
    if mode() != "mock":
        raise HTTPException(404, "Unavailable")
    return await reconcile(order_id, owner.id, simulated=payload.outcome)


@router.post("/payments/webhook")
async def webhook(payload: Webhook) -> dict[str, bool]:
    if mode() not in ("yookassa_test", "yookassa_live"):
        raise HTTPException(404, "Unavailable")
    if payload.event == "refund.succeeded":
        if payload.object.payment_id is None:
            raise HTTPException(422, "Payment ID required")
        try:
            await reconcile_refund_notification(payload.object.id, payload.object.payment_id)
        except ProviderUnavailable as exc:
            raise HTTPException(503, "Provider unavailable") from exc
        return {"ok": True}
    # Never use the supplied status/amount. Only reconcile known payment IDs.
    async with sessions() as db:
        order_id = await db.scalar(
            select(PaymentOrder.id).where(PaymentOrder.provider_id == payload.object.id)
        )
    if order_id:
        await reconcile(order_id, webhook_id=payload.object.id)
    return {"ok": True}


@router.get("/admin/payments")
async def admin_orders(
    _: Admin,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
    status: OrderStatus | None = None,
    payment_mode: Mode | None = None,
    creator_id: UUID | None = None,
) -> AdminOrderPage:
    async with sessions() as db:
        query = select(PaymentOrder)
        if status is not None:
            query = query.where(PaymentOrder.status == status)
        if payment_mode is not None:
            query = query.where(PaymentOrder.mode == payment_mode)
        if creator_id is not None:
            query = query.where(PaymentOrder.creator_id == creator_id)
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = await db.scalars(
            query.order_by(PaymentOrder.created_at.desc(), PaymentOrder.id)
            .limit(limit)
            .offset(offset)
        )
        return AdminOrderPage(
            items=[AdminOrder.model_validate(row, from_attributes=True) for row in rows],
            total=total,
        )


@router.put("/admin/payments/tariff", dependencies=[Depends(same_origin)])
async def update_tariff(payload: TariffView, actor: Admin) -> TariffView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await tariff(db, True)
        if row.revision != payload.revision:
            raise HTTPException(409, "Stale tariff")
        row.label, row.amount_minor, row.enabled = (
            payload.label,
            payload.amount_minor,
            payload.enabled,
        )
        row.revision += 1
        record(db, actor, "tariff.updated", str(row.id), f"revision={row.revision}")
        return TariffView.model_validate(row, from_attributes=True)


@router.put("/admin/payments/addons/{product}", dependencies=[Depends(same_origin)])
async def update_addon(product: AddonProduct, payload: TariffView, actor: Admin) -> AddonTariff:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(
            select(Tariff).where(Tariff.id == PRODUCTS[product][0]).with_for_update()
        )
        if row is None or row.revision != payload.revision:
            raise HTTPException(409, "Stale tariff")
        row.label, row.amount_minor, row.enabled = (
            payload.label,
            payload.amount_minor,
            payload.enabled,
        )
        row.revision += 1
        record(db, actor, "tariff.updated", product, f"revision={row.revision}")
        return addon_view(product, row)


@router.post("/admin/payments/{order_id}/refresh", dependencies=[Depends(same_origin)])
async def admin_refresh(order_id: UUID, _: Admin) -> AdminOrder:
    await reconcile(order_id)
    async with sessions() as db:
        row = await db.get(PaymentOrder, order_id)
        if row is None:
            raise HTTPException(404, "Order not found")
        return AdminOrder.model_validate(row, from_attributes=True)
