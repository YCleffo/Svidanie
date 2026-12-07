"""Administrative merchant credential setup, without returning any secret values."""

from typing import Annotated, cast

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select

from app.admin.audit import record
from app.auth.contracts import LoginRequest
from app.auth.router import check_login, current_account, same_origin, sessions, view
from app.auth.telegram_link import locked_account
from app.config import settings
from app.core.installation import telegram_settings
from app.payments.credentials import (
    MerchantCredential,
    MerchantMode,
    allowed_modes,
    encrypt_key,
    has_vault,
    lock_configuration,
    runtime_config,
    target_mode,
)
from app.payments.models import PaymentOrder
from app.payments.provider import configured_mode

router = APIRouter(
    prefix="/api/admin/payments/credentials",
    tags=["payments"],
    dependencies=[Depends(current_account)],
)


class CredentialStatus(BaseModel):
    mode: MerchantMode
    shop_id: str | None = None
    configured: bool = False
    source: str = "none"
    revision: int = 0


class CredentialConfig(BaseModel):
    editable: bool
    active_mode: str
    deployment_target: MerchantMode | None
    telegram_configured: bool
    shops: list[CredentialStatus]


class CredentialInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shop_id: Annotated[str, Field(pattern=r"^[0-9]{1,64}$")]
    secret_key: Annotated[SecretStr, Field(min_length=6, max_length=256)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]
    revision: Annotated[int, Field(ge=0)]


def prefix_valid(mode: MerchantMode, secret: str) -> bool:
    return (
        mode == "yookassa_live"
        and secret.startswith("live_")
        and secret.isascii()
        and all(c.isalnum() or c in "_-" for c in secret)
    )


async def verify_provider(mode: MerchantMode, shop: str, secret: str) -> None:
    # Fixed destination, authenticated read-only request; never create a payment.
    if mode != "yookassa_live":
        raise HTTPException(422, "Invalid merchant mode")
    try:
        async with httpx.AsyncClient(
            auth=(shop, secret), timeout=10, follow_redirects=False, trust_env=False
        ) as client:
            response = await client.get("https://api.yookassa.ru/v3/payments", params={"limit": 1})
            response.raise_for_status()
            raw: object = response.json()
            if not isinstance(raw, dict):
                raise ValueError
            data = cast(dict[str, object], raw)
            items = data.get("items")
            if data.get("type") != "list" or not isinstance(items, list):
                raise ValueError
            if any(
                not isinstance(row, dict) or cast(dict[str, object], row).get("test") is not False
                for row in cast(list[object], items)
            ):
                raise ValueError
    except (httpx.HTTPError, ValueError):
        raise HTTPException(422, "Provider verification failed") from None


@router.get("")
async def status(response: Response) -> CredentialConfig:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        shops: list[CredentialStatus] = []
        for mode in allowed_modes():
            row = await db.get(MerchantCredential, mode)
            if row is not None:
                shops.append(
                    CredentialStatus(
                        mode=mode,
                        shop_id=row.shop_id,
                        configured=True,
                        source="vault",
                        revision=row.revision,
                    )
                )
            else:
                configured = settings.payment_mode == mode and bool(
                    settings.yookassa_shop_id and settings.yookassa_secret_key
                )
                shops.append(
                    CredentialStatus(
                        mode=mode,
                        shop_id=settings.yookassa_shop_id if configured else None,
                        configured=configured,
                        source="environment" if configured else "none",
                    )
                )
        return CredentialConfig(
            editable=has_vault(),
            active_mode=configured_mode(await runtime_config(db)),
            deployment_target=target_mode(),
            telegram_configured=bool(
                telegram_settings().telegram_bot_token and telegram_settings().telegram_bot_username
            ),
            shops=shops,
        )


@router.put("/{mode}", dependencies=[Depends(same_origin)])
async def save(
    mode: MerchantMode, payload: CredentialInput, request: Request, response: Response
) -> CredentialStatus:
    if not has_vault():
        raise HTTPException(403, "Merchant configuration unavailable")
    secret = payload.secret_key.get_secret_value()
    if not prefix_valid(mode, secret):
        raise HTTPException(422, "Invalid key type")
    async with sessions() as db, db.begin():
        account, _ = await locked_account(db, request)
        verified = await check_login(
            db, LoginRequest(login=account.login, password=payload.password.get_secret_value())
        )
    if verified is None:
        raise HTTPException(401, "Invalid credentials")
    await verify_provider(mode, payload.shop_id, secret)
    async with sessions() as db, db.begin():
        account, _ = await locked_account(db, request)
        if account.id != verified.id or account.password_hash != verified.password_hash:
            raise HTTPException(401, "Authentication changed")
        await lock_configuration(db, exclusive=True)
        row = await db.get(MerchantCredential, mode)
        if (row.revision if row else 0) != payload.revision:
            raise HTTPException(409, "Stale configuration")
        # Never orphan a payment or its future refund by replacing its merchant.
        other = await db.scalar(
            select(PaymentOrder.id)
            .where(PaymentOrder.mode == mode, PaymentOrder.shop_id != payload.shop_id)
            .limit(1)
        )
        if other is not None:
            raise HTTPException(409, "Existing orders require the original merchant")
        ciphertext = encrypt_key(mode, payload.shop_id, secret)
        if row is None:
            row = MerchantCredential(
                mode=mode, shop_id=payload.shop_id, ciphertext=ciphertext, revision=1
            )
            db.add(row)
        else:
            row.shop_id, row.ciphertext = payload.shop_id, ciphertext
            row.revision += 1
        record(db, view(account), "payments.credentials.updated", mode)
        result = CredentialStatus(
            mode=mode, shop_id=row.shop_id, configured=True, source="vault", revision=row.revision
        )
    response.headers["Cache-Control"] = "no-store"
    return result
