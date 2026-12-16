from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.identity.router import CreatorView, me
from app.payments.addons import PRODUCTS, addon_view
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
    PromoQuote,
    TariffView,
    Webhook,
)
from app.payments.credentials import runtime_config
from app.payments.models import PaymentOrder, Tariff
from app.payments.provider import ProviderUnavailable, configured_mode, runtime_mode
from app.payments.refund_service import reconcile_refund_notification
from app.payments.service import checkout as create_order
from app.payments.service import preview_checkout, reconcile, view

router = APIRouter(prefix="/api", tags=["payments"])
Owner = Annotated[CreatorView, Depends(me)]
Admin = Annotated[AccountView, Depends(current_account)]


async def tariff(db: AsyncSession, lock: bool = False, tariff_id: int = 1) -> Tariff:
    stmt = select(Tariff).where(Tariff.id == tariff_id)
    row = await db.scalar(stmt.with_for_update() if lock else stmt)
    if row is None:
        raise HTTPException(503, "Tariff unavailable")
    return row


@router.get("/payments/config")
async def config() -> PaymentConfig:
    async with sessions() as db:
        row = await tariff(db)
        runtime = await runtime_config(db)
        selected = configured_mode(runtime)
        addons: list[AddonTariff] = []
        for product, (tariff_id, _, _) in PRODUCTS.items():
            addon = await db.get(Tariff, tariff_id)
            if addon is not None:
                addons.append(addon_view(product, addon))
        premium = await db.get(Tariff, 6)
        return PaymentConfig(
            premium=TariffView.model_validate(premium, from_attributes=True) if premium else None,
            premium_available=bool(premium and premium.enabled and selected != "disabled"),
            addons=addons,
            mode=selected,
            tariff=TariffView.model_validate(row, from_attributes=True),
            available=selected != "disabled" and row.enabled,
        )


@router.post("/payments/quote", dependencies=[Depends(same_origin)])
async def quote(payload: Checkout, owner: Owner) -> PromoQuote:
    return await preview_checkout(payload, owner.id, miniapp=owner.miniapp)


@router.post("/payments/checkout", dependencies=[Depends(same_origin)])
async def checkout(payload: Checkout, owner: Owner) -> OrderView:
    return await create_order(payload, owner.id, miniapp=owner.miniapp)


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
    if await runtime_mode() != "mock":
        raise HTTPException(404, "Unavailable")
    return await reconcile(order_id, owner.id, simulated=payload.outcome)


@router.post("/payments/webhook")
async def webhook(payload: Webhook) -> dict[str, bool]:
    if await runtime_mode() not in ("yookassa_test", "yookassa_live"):
        raise HTTPException(404, "Unavailable")
    if payload.event == "refund.succeeded":
        if payload.object.payment_id is None:
            raise HTTPException(422, "Payment ID required")
        try:
            await reconcile_refund_notification(payload.object.id, payload.object.payment_id)
        except ProviderUnavailable as exc:
            raise HTTPException(503, "Provider unavailable") from exc
        return {"ok": True}
    # Notification metadata is only a lookup hint. The authenticated provider GET
    # must independently confirm the order ID, amount, shop, mode and payment ID.
    async with sessions() as db:
        order_id = await db.scalar(
            select(PaymentOrder.id).where(PaymentOrder.provider_id == payload.object.id)
        )
        if order_id is None:
            try:
                hinted_id = UUID(payload.object.metadata.get("order_id", ""))
            except ValueError:
                hinted_id = None
            if hinted_id is not None:
                order_id = await db.scalar(
                    select(PaymentOrder.id).where(
                        PaymentOrder.id == hinted_id,
                        PaymentOrder.provider_id.is_(None),
                        PaymentOrder.mode.in_(("yookassa_test", "yookassa_live")),
                        PaymentOrder.status.in_(("creating", "pending", "review")),
                    )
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
    return await save_tariff(payload, actor, 1)


@router.put("/admin/payments/premium", dependencies=[Depends(same_origin)])
async def update_premium(payload: TariffView, actor: Admin) -> TariffView:
    return await save_tariff(payload, actor, 6)


async def save_tariff(payload: TariffView, actor: Admin, tariff_id: int) -> TariffView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await tariff(db, True, tariff_id)
        if row.revision != payload.revision:
            raise HTTPException(409, "Stale tariff")
        row.label, row.amount_minor, row.old_amount_minor, row.enabled = (
            payload.label,
            payload.amount_minor,
            payload.old_amount_minor,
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
        row.label, row.amount_minor, row.old_amount_minor, row.enabled = (
            payload.label,
            payload.amount_minor,
            payload.old_amount_minor,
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
