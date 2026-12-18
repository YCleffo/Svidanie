"""Buy one publication for another person using the existing payment ledger."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import same_origin, sessions
from app.auth.security import new_token, token_digest
from app.catalog.contracts import Contract
from app.identity.models import Creator
from app.identity.router import CreatorView, me
from app.identity.telegram_notifications import schedule_expiry
from app.invitations.access import PUBLICATION_DAYS
from app.invitations.models import Invitation
from app.payments.addons import pending
from app.payments.contracts import OrderView, valid_customer_contact
from app.payments.credentials import lock_configuration, runtime_config
from app.payments.models import GiftCertificate, PaymentOrder, RefundOperation, Tariff
from app.payments.provider import configured_mode
from app.payments.service import active_order, reconcile, view
from app.payments.stars_models import StarsPayment, StarsTariff
from app.payments.stars_provider import STARS_MODE, invoice_payload
from app.payments.stars_service import enabled as stars_enabled

router = APIRouter(prefix="/api/payments/gifts", tags=["payments"])
Owner = Annotated[CreatorView, Depends(me)]
GiftCode = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]


class GiftCheckout(Contract):
    order_id: UUID
    tariff_revision: int = Field(ge=1)
    currency: Literal["RUB", "XTR"] = "RUB"
    customer_contact: str | None = Field(default=None, max_length=254)

    _contact = field_validator("customer_contact")(valid_customer_contact)


class GiftView(Contract):
    order_id: UUID
    order: OrderView
    status: Literal["awaiting_payment", "available", "redeemed", "revoked", "cancelled", "review"]
    issued: bool
    redeemed_at: datetime | None


class GiftPage(Contract):
    purchase_available: bool
    items: list[GiftView]
    total: int


class GiftSecret(Contract):
    code: GiftCode


class GiftRedeem(Contract):
    code: GiftCode
    invitation_id: UUID
    revision: int = Field(ge=1)


class GiftRedemption(Contract):
    invitation_id: UUID
    expires_at: datetime


async def payment_channel(db: AsyncSession, miniapp: bool) -> tuple[str, bool]:
    config = await runtime_config(db)
    selected = configured_mode(config)
    if miniapp and selected != "mock":
        if not stars_enabled():
            raise HTTPException(503, "Stars unavailable")
        selected = STARS_MODE
    if selected == "disabled":
        raise HTTPException(503, "Payments unavailable")
    test = selected in ("mock", "yookassa_test") or config.deployment_mode != "production"
    return selected, test


async def usable(db: AsyncSession, order: PaymentOrder, gift: GiftCertificate) -> bool:
    if (
        order.product != "gift_certificate"
        or order.status != "succeeded"
        or order.benefits_revoked
        or gift.redeemed_at is not None
    ):
        return False
    return (
        await db.scalar(
            select(RefundOperation.id).where(
                RefundOperation.order_id == order.id,
                RefundOperation.status.in_(("creating", "pending", "review", "succeeded")),
            )
        )
        is None
    )


def gift_view(order: PaymentOrder, gift: GiftCertificate) -> GiftView:
    status: Literal[
        "awaiting_payment", "available", "redeemed", "revoked", "cancelled", "review"
    ] = "awaiting_payment"
    if order.benefits_revoked:
        status = "revoked"
    elif order.status == "canceled":
        status = "cancelled"
    elif order.status == "review":
        status = "review"
    elif order.status == "succeeded":
        status = "redeemed" if gift.redeemed_at else "available"
    return GiftView(
        order_id=order.id,
        order=view(order),
        status=status,
        issued=gift.code_hash is not None,
        redeemed_at=gift.redeemed_at,
    )


@router.get("")
async def list_gifts(
    owner: Owner,
    response: Response,
    limit: Annotated[int, Query(ge=1, le=100)] = 15,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> GiftPage:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        rows = await db.execute(
            select(PaymentOrder, GiftCertificate)
            .join(GiftCertificate, GiftCertificate.order_id == PaymentOrder.id)
            .where(PaymentOrder.creator_id == owner.id)
            .order_by(PaymentOrder.created_at.desc(), PaymentOrder.id)
            .limit(limit)
            .offset(offset)
        )
        total = (
            await db.scalar(
                select(func.count())
                .select_from(GiftCertificate)
                .join(PaymentOrder, PaymentOrder.id == GiftCertificate.order_id)
                .where(PaymentOrder.creator_id == owner.id)
            )
            or 0
        )
        config = await runtime_config(db)
        try:
            _, test = await payment_channel(db, owner.miniapp)
            purchase_available = test or config.gift_certificates_live_enabled
        except HTTPException:
            purchase_available = False
        return GiftPage(
            purchase_available=purchase_available,
            items=[gift_view(order, gift) for order, gift in rows],
            total=total,
        )


@router.post("/checkout", dependencies=[Depends(same_origin)])
async def buy_gift(payload: GiftCheckout, owner: Owner, response: Response) -> OrderView:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await lock_configuration(db)
        selected, test = await payment_channel(db, owner.miniapp)
        if payload.currency != ("XTR" if selected == STARS_MODE else "RUB"):
            raise HTTPException(409, "Currency changed")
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
        creator = await db.scalar(select(Creator).where(Creator.id == owner.id).with_for_update())
        if creator is None:
            raise HTTPException(401, "Authentication required")
        existing = await db.get(PaymentOrder, payload.order_id)
        if existing is not None:
            if (
                existing.creator_id != owner.id
                or existing.product != "gift_certificate"
                or existing.mode != selected
            ):
                raise HTTPException(409, "Order unavailable")
        else:
            config = await runtime_config(db)
            if not test and not config.gift_certificates_live_enabled:
                raise HTTPException(503, "Gift sales disabled")
            if (
                await db.scalar(
                    select(PaymentOrder.id)
                    .where(
                        PaymentOrder.creator_id == owner.id,
                        PaymentOrder.product == "gift_certificate",
                        PaymentOrder.status.in_(("creating", "pending", "review")),
                    )
                    .limit(1)
                )
                is not None
            ):
                raise HTTPException(409, "Complete existing gift payment first")
            price: Tariff | StarsTariff | None
            if selected == STARS_MODE:
                price = await db.scalar(
                    select(StarsTariff)
                    .where(StarsTariff.product == "publication")
                    .with_for_update()
                )
            else:
                price = await db.get(Tariff, 1, with_for_update=True)
            if price is None or not price.enabled or price.revision != payload.tariff_revision:
                raise HTTPException(409, "Tariff changed or disabled")
            config = await runtime_config(db)
            now = datetime.now(UTC)
            result = await db.execute(
                insert(PaymentOrder)
                .values(
                    id=payload.order_id,
                    invitation_id=None,
                    creator_id=owner.id,
                    invitation_revision=0,
                    product="gift_certificate",
                    amount_minor=price.amount_xtr
                    if isinstance(price, StarsTariff)
                    else price.amount_minor,
                    label="Подарочный сертификат на публикацию",
                    mode=selected,
                    shop_id="telegram"
                    if selected == STARS_MODE
                    else ("mock" if selected == "mock" else config.yookassa_shop_id),
                    return_url=config.payment_return_origin.rstrip("/")
                    + f"/account?paid_order={payload.order_id}",
                    customer_contact=payload.customer_contact,
                    status="creating",
                    created_at=now,
                    updated_at=now,
                )
                .on_conflict_do_nothing(index_elements=[PaymentOrder.id])
                .returning(PaymentOrder.id)
            )
            if result.scalar_one_or_none() is None:
                raise HTTPException(409, "Order unavailable")
            db.add(GiftCertificate(order_id=payload.order_id, test_environment=test))
            if selected == STARS_MODE:
                if creator.telegram_id is None:
                    raise HTTPException(409, "Telegram account required")
                db.add(
                    StarsPayment(
                        order_id=payload.order_id,
                        telegram_user_id=creator.telegram_id,
                        invoice_payload=invoice_payload(payload.order_id),
                    )
                )
    return await reconcile(payload.order_id, owner.id)


@router.post("/{order_id}/code", dependencies=[Depends(same_origin)])
async def issue_code(order_id: UUID, owner: Owner, response: Response) -> GiftSecret:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        order = await db.scalar(
            select(PaymentOrder)
            .where(PaymentOrder.id == order_id, PaymentOrder.creator_id == owner.id)
            .with_for_update()
        )
        if order is None:
            raise HTTPException(404, "Gift unavailable")
        gift = await db.get(GiftCertificate, order_id, with_for_update=True)
        if gift is None or not await usable(db, order, gift):
            raise HTTPException(409, "Gift unavailable")
        code = new_token()
        gift.code_hash = token_digest(code)
        return GiftSecret(code=code)


@router.post("/redeem", dependencies=[Depends(same_origin)])
async def redeem(payload: GiftRedeem, owner: Owner, response: Response) -> GiftRedemption:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await lock_configuration(db)
        config = await runtime_config(db)
        test = config.deployment_mode != "production"
        digest = token_digest(payload.code)
        ident = await db.scalar(
            select(GiftCertificate.order_id).where(GiftCertificate.code_hash == digest)
        )
        if ident is None:
            raise HTTPException(422, "Gift unavailable")
        order = await db.get(PaymentOrder, ident, with_for_update=True)
        gift = await db.get(GiftCertificate, ident, with_for_update=True)
        if (
            order is None
            or gift is None
            or gift.code_hash != digest
            or gift.test_environment != test
        ):
            raise HTTPException(422, "Gift unavailable")
        if test:
            selected, _ = await payment_channel(db, owner.miniapp)
            if order.mode != selected:
                raise HTTPException(422, "Gift unavailable")
        invitation = await db.scalar(
            select(Invitation)
            .where(Invitation.id == payload.invitation_id, Invitation.creator_id == owner.id)
            .with_for_update()
        )
        if invitation is None:
            raise HTTPException(404, "Invitation not found")
        if (
            gift.redeemed_invitation_id == invitation.id
            and gift.redeemed_at
            and order.status == "succeeded"
            and not order.benefits_revoked
            and invitation.status == "published"
            and invitation.expires_at
        ):
            return GiftRedemption(invitation_id=invitation.id, expires_at=invitation.expires_at)
        if not await usable(db, order, gift):
            raise HTTPException(422, "Gift unavailable")
        if (
            invitation.status != "draft"
            or invitation.revision != payload.revision
            or await pending(db, invitation.id)
            or await active_order(db, invitation.id)
        ):
            raise HTTPException(409, "Draft changed or has a payment")
        now = datetime.now(UTC)
        expires_at = now + timedelta(days=PUBLICATION_DAYS)
        invitation.status, invitation.token, invitation.expires_at = (
            "published",
            new_token(),
            expires_at,
        )
        invitation.revision += 1
        gift.redeemed_invitation_id, gift.redeemed_at = invitation.id, now
        if not test:
            await schedule_expiry(db, owner.id, invitation.id, expires_at)
        return GiftRedemption(invitation_id=invitation.id, expires_at=expires_at)
