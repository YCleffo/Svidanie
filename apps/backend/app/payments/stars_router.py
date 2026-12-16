"""Read and configure separate XTR tariffs and checkout availability."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.config import settings
from app.payments.contracts import TariffProduct
from app.payments.stars_models import StarsTariff
from app.payments.stars_service import enabled

router = APIRouter(prefix="/api", tags=["stars"])


class StarsPriceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: Annotated[str, Field(min_length=1, max_length=100)]
    amount_xtr: Annotated[int, Field(strict=True, ge=1, le=10000)]
    old_amount_xtr: Annotated[int | None, Field(strict=True, ge=1, le=10000)] = None
    enabled: bool
    revision: Annotated[int, Field(ge=1)]

    @model_validator(mode="after")
    def valid_old_amount(self) -> "StarsPriceInput":
        if self.old_amount_xtr is not None and self.old_amount_xtr <= self.amount_xtr:
            raise ValueError("Old price must be greater than the current price")
        return self


class StarsPrice(StarsPriceInput):
    model_config = ConfigDict(from_attributes=True)
    product: TariffProduct


class StarsConfig(BaseModel):
    currency: str = "XTR"
    available: bool = False
    refunds_available: bool = False
    tariffs: list[StarsPrice]


async def prices() -> list[StarsPrice]:
    async with sessions() as db:
        rows = await db.scalars(select(StarsTariff).order_by(StarsTariff.product))
        return [StarsPrice.model_validate(row) for row in rows]


@router.get("/payments/stars/config")
async def config(response: Response) -> StarsConfig:
    response.headers["Cache-Control"] = "no-store"
    return StarsConfig(
        available=enabled(),
        refunds_available=enabled() and settings.telegram_stars_refunds_enabled,
        tariffs=await prices(),
    )


@router.get("/admin/payments/stars/tariffs")
async def list_tariffs(_: Actor, response: Response) -> list[StarsPrice]:
    response.headers["Cache-Control"] = "no-store"
    return await prices()


@router.put("/admin/payments/stars/tariffs/{product}", dependencies=[Depends(same_origin)])
async def update_tariff(
    product: TariffProduct, payload: StarsPriceInput, actor: Actor
) -> StarsPrice:
    if not payload.label.strip():
        raise HTTPException(422, "Label required")
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(
            select(StarsTariff).where(StarsTariff.product == product).with_for_update()
        )
        if row is None or row.revision != payload.revision:
            raise HTTPException(409, "Stale Stars tariff")
        row.label = payload.label.strip()
        row.amount_xtr = payload.amount_xtr
        row.old_amount_xtr = payload.old_amount_xtr
        row.enabled = payload.enabled
        row.revision += 1
        record(db, actor, "stars.tariff.updated", product, f"revision={row.revision}")
        return StarsPrice.model_validate(row)
