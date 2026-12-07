"""Publication discounts. Order rows are the durable redemption ledger."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import AwareDatetime, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.catalog.contracts import Contract
from app.payments.contracts import PromoCode, PromoQuote
from app.payments.models import PaymentOrder, Promotion

router = APIRouter(prefix="/api/admin/promotions", tags=["payments"])
Scope = Literal["live", "test"]


class PromotionInput(Contract):
    percent: int = Field(ge=1, le=90)
    max_uses: int = Field(ge=1, le=100000)
    scope: Scope
    enabled: bool = True
    expires_at: AwareDatetime | None = None
    revision: int = Field(ge=0)


class PromotionView(PromotionInput):
    code: PromoCode
    used: int


class PromotionPage(Contract):
    items: list[PromotionView]
    total: int


def discounted_amount(original: int, percent: int, currency: str) -> int:
    minimum = 1 if currency == "XTR" else 100
    return max(minimum, original - original * percent // 100)


def reserved(code: str):
    return (
        PaymentOrder.promo_code == code,
        (PaymentOrder.status != "canceled") | PaymentOrder.benefits_revoked.is_(True),
    )


async def usage(db: AsyncSession, code: str) -> int:
    return (
        await db.scalar(select(func.count()).select_from(PaymentOrder).where(*reserved(code))) or 0
    )


def scope_for(mode: str, production: bool) -> Scope:
    return "live" if production and mode in ("yookassa_live", "telegram_stars") else "test"


async def discount_quote(
    db: AsyncSession,
    code: str,
    owner_id: UUID,
    original: int,
    currency: Literal["RUB", "XTR"],
    scope: Scope,
) -> PromoQuote:
    promo = await db.scalar(select(Promotion).where(Promotion.code == code).with_for_update())
    now = datetime.now(UTC)
    if (
        promo is None
        or not promo.enabled
        or promo.scope != scope
        or (promo.expires_at is not None and promo.expires_at <= now)
    ):
        raise HTTPException(422, "Promotion unavailable")
    if (
        await usage(db, code) >= promo.max_uses
        or await db.scalar(
            select(PaymentOrder.id)
            .where(*reserved(code), PaymentOrder.creator_id == owner_id)
            .limit(1)
        )
        is not None
    ):
        raise HTTPException(422, "Promotion unavailable")
    amount = discounted_amount(original, promo.percent, currency)
    if amount >= original:
        raise HTTPException(422, "Promotion unavailable")
    return PromoQuote(
        code=code, original_amount_minor=original, amount_minor=amount, currency=currency
    )


def view(row: Promotion, used: int) -> PromotionView:
    return PromotionView(
        code=row.code,
        percent=row.percent,
        max_uses=row.max_uses,
        scope="live" if row.scope == "live" else "test",
        enabled=row.enabled,
        expires_at=row.expires_at,
        revision=row.revision,
        used=used,
    )


@router.get("")
async def list_promotions(
    _: Actor,
    response: Response,
    limit: Annotated[int, Query(ge=1, le=100)] = 15,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PromotionPage:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        total = await db.scalar(select(func.count()).select_from(Promotion)) or 0
        count = (
            select(func.count())
            .select_from(PaymentOrder)
            .where(
                PaymentOrder.promo_code == Promotion.code,
                (PaymentOrder.status != "canceled") | PaymentOrder.benefits_revoked.is_(True),
            )
            .correlate(Promotion)
            .scalar_subquery()
        )
        rows = await db.execute(
            select(Promotion, count).order_by(Promotion.code).limit(limit).offset(offset)
        )
        return PromotionPage(items=[view(row, used) for row, used in rows], total=total)


@router.put("/{code}", dependencies=[Depends(same_origin)])
async def save_promotion(
    code: PromoCode, payload: PromotionInput, actor: Actor, response: Response
) -> PromotionView:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        # Unique code also serializes concurrent creation by different admins.
        from sqlalchemy.dialects.postgresql import insert

        if payload.revision == 0:
            await db.execute(
                insert(Promotion)
                .values(
                    code=code,
                    percent=payload.percent,
                    scope=payload.scope,
                    max_uses=payload.max_uses,
                    enabled=payload.enabled,
                    expires_at=payload.expires_at,
                    revision=0,
                )
                .on_conflict_do_nothing(index_elements=[Promotion.code])
            )
        row = await db.scalar(select(Promotion).where(Promotion.code == code).with_for_update())
        if row is None or row.revision != payload.revision or row.scope != payload.scope:
            raise HTTPException(409, "Promotion changed or scope is immutable")
        used = await usage(db, code)
        if payload.max_uses < used:
            raise HTTPException(422, "Limit below reserved uses")
        if (
            payload.enabled
            and payload.expires_at is not None
            and payload.expires_at <= datetime.now(UTC)
        ):
            raise HTTPException(422, "Expiration must be in the future")
        row.percent, row.max_uses, row.enabled, row.expires_at = (
            payload.percent,
            payload.max_uses,
            payload.enabled,
            payload.expires_at,
        )
        row.revision += 1
        record(db, actor, "promotion.saved", code, payload.scope)
        await db.flush()
        return view(row, used)
