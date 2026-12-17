"""Authenticated first-run wizard and post-installation Telegram credential rotation."""

import asyncio
import re
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.auth.contracts import LoginRequest
from app.auth.models import Account
from app.auth.router import check_login, current_account, same_origin, sessions, view
from app.auth.telegram_link import locked_account
from app.branding.executor import Executor, branding_row, executor_view
from app.config import settings
from app.core.installation import (
    InstallationState,
    encrypt_token,
    installation_required,
    polling_ready,
    public_setup_required,
    read_installation,
    telegram_config,
)
from app.core.telegram import make_bot
from app.legal import TEMPLATE_TITLES, active_revision
from app.payments.credentials import has_vault, lock_configuration, merchant_config
from app.payments.credentials_router import verify_provider
from app.payments.models import Tariff
from app.payments.provider import configured_mode

router = APIRouter(tags=["installation"])
admin = APIRouter(prefix="/api/admin/installation", dependencies=[Depends(current_account)])


class PublicInstallation(BaseModel):
    required: bool
    preview: bool = False


class InstallationView(PublicInstallation):
    production: bool
    vault_available: bool
    telegram_configured: bool
    telegram_username: str | None
    telegram_revision: int
    telegram_ready: bool
    payments_configured: bool
    payment_policy_ready: bool
    legal_ready: bool
    executor_ready: bool
    branding_ready: bool
    tariffs_ready: bool
    payments_approved: bool
    public_since: datetime | None
    completed_at: datetime | None


def approval_blockers(result: InstallationView) -> list[str]:
    """Commercial payment approval is confirmed manually and does not track legal documents."""
    checks = (
        ("telegram_ready", result.telegram_ready),
        ("payment_policy_ready", result.payment_policy_ready),
        ("executor_ready", result.executor_ready),
        ("tariffs_ready", result.tariffs_ready),
    )
    return [name for name, ready in checks if not ready]


class TelegramInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: Annotated[SecretStr, Field(min_length=8, max_length=256)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]
    revision: Annotated[int, Field(ge=0)]


class PasswordInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class CompleteInput(PasswordInput):
    confirm_live: bool
    confirm_fiscal: bool


def require_production() -> None:
    if settings.deployment_mode != "production" or not has_vault():
        raise HTTPException(403, "Production installation vault unavailable")


async def reauthenticate(request: Request, password: SecretStr) -> Account:
    async with sessions() as db, db.begin():
        account, _ = await locked_account(db, request)
        verified = await check_login(
            db, LoginRequest(login=account.login, password=password.get_secret_value())
        )
    if verified is None:
        raise HTTPException(401, "Invalid credentials")
    return verified


async def verify_account(db: AsyncSession, request: Request, verified: Account) -> Account:
    account, _ = await locked_account(db, request)
    if account.id != verified.id or account.password_hash != verified.password_hash:
        raise HTTPException(401, "Authentication changed")
    return account


async def verify_telegram(token: str) -> tuple[int, str]:
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise HTTPException(422, "Invalid Telegram token")
    try:
        async with asyncio.timeout(15), make_bot(token=token) as bot:
            identity = await bot.get_me()
            webhook = await bot.get_webhook_info()
            if (
                not identity.is_bot
                or not identity.username
                or not re.fullmatch(r"[A-Za-z0-9_]{5,32}", identity.username)
                or str(identity.id) != token.split(":", 1)[0]
                or webhook.url
            ):
                raise ValueError
            return identity.id, identity.username
    except Exception:
        raise HTTPException(
            422, "Telegram verification failed; polling requires no webhook"
        ) from None


async def legal_ready(db: AsyncSession, executor: Executor) -> bool:
    identity = executor.model_dump(
        include={"legal_name", "inn", "legal_address", "email", "website"}
    )
    for slug in TEMPLATE_TITLES:
        revision = await db.scalar(active_revision(slug))
        if (
            revision is None
            or revision.published_html is None
            or revision.variable_snapshot is None
        ):
            return False
        if not all(
            value and revision.variable_snapshot.get(key) == value
            for key, value in identity.items()
        ):
            return False
    return True


async def status_view(
    db: AsyncSession, row: InstallationState | None, *, lock: bool = False
) -> InstallationView:
    production = settings.deployment_mode == "production"
    config = telegram_config(row)
    payment = await merchant_config(db)
    brand = await branding_row(db, lock=lock)
    executor = executor_view(brand)
    tariffs = list(
        await db.scalars(
            select(Tariff).order_by(Tariff.id).with_for_update(read=True)
            if lock
            else select(Tariff).order_by(Tariff.id)
        )
    )
    required = public_setup_required(row)
    approved = bool(row and row.payments_approved_at and row.completed_at)
    candidate = payment.model_copy(
        update={
            "payment_live_approved": True,
            "payment_fiscal_external_confirmed": True,
        }
    )
    return InstallationView(
        required=required,
        preview=production and not required and not approved,
        production=production,
        vault_available=has_vault(),
        telegram_configured=bool(config.telegram_bot_token),
        telegram_username=config.telegram_bot_username or None,
        telegram_revision=row.telegram_revision if row else 0,
        telegram_ready=polling_ready(row) and bool(config.telegram_bot_token),
        payments_configured=bool(
            payment.yookassa_shop_id and payment.yookassa_secret_key.startswith("live_")
        ),
        payment_policy_ready=configured_mode(candidate) == "yookassa_live",
        legal_ready=await legal_ready(db, executor),
        executor_ready=executor.ready,
        branding_ready=bool(brand.description.strip()),
        tariffs_ready=any(
            item.id == 1 and item.enabled and item.amount_minor > 0 for item in tariffs
        ),
        payments_approved=approved,
        public_since=row.public_since if row else None,
        completed_at=row.completed_at if row else None,
    )


@router.get("/api/installation")
async def public_status(response: Response) -> PublicInstallation:
    response.headers["Cache-Control"] = "no-store"
    if settings.deployment_mode != "production":
        return PublicInstallation(required=False)
    row = await read_installation()
    required = public_setup_required(row)
    return PublicInstallation(
        required=required, preview=not required and installation_required(row)
    )


@admin.get("")
async def status(response: Response) -> InstallationView:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        return await status_view(db, await read_installation(db))


@admin.put("/telegram", dependencies=[Depends(same_origin)])
async def save_telegram(
    payload: TelegramInput, request: Request, response: Response
) -> InstallationView:
    require_production()
    verified = await reauthenticate(request, payload.password)
    token = payload.token.get_secret_value()
    bot_id, username = await verify_telegram(token)
    async with sessions() as db, db.begin():
        account = await verify_account(db, request, verified)
        row = await db.get(InstallationState, 1, with_for_update=True)
        if row is None or row.telegram_revision != payload.revision:
            raise HTTPException(409, "Stale installation")
        if row.completed_at is not None and row.telegram_id != bot_id:
            raise HTTPException(409, "Existing installation requires the same bot identity")
        row.telegram_ciphertext = encrypt_token(settings, bot_id, username, token)
        row.telegram_id, row.telegram_username = bot_id, username
        row.telegram_revision += 1
        row.bot_ready_revision, row.bot_seen_at = 0, None
        record(db, view(account), "installation.telegram.updated", str(bot_id))
        result = await status_view(db, row)
    response.headers["Cache-Control"] = "no-store"
    return result


@admin.post("/public-preview", dependencies=[Depends(same_origin)])
async def open_public_preview(
    payload: PasswordInput, request: Request, response: Response
) -> InstallationView:
    require_production()
    verified = await reauthenticate(request, payload.password)
    async with sessions() as db, db.begin():
        account = await verify_account(db, request, verified)
        row = await db.get(InstallationState, 1, with_for_update=True)
        if row is None:
            raise HTTPException(409, "Installation state missing")
        if public_setup_required(row):
            result = await status_view(db, row, lock=True)
            if not (
                result.executor_ready
                and result.branding_ready
                and result.tariffs_ready
                and result.legal_ready
            ):
                raise HTTPException(409, "Public launch prerequisites are incomplete")
            row.public_since = datetime.now(UTC)
            record(db, view(account), "installation.public_preview", "production")
        result = await status_view(db, row)
    response.headers["Cache-Control"] = "no-store"
    return result


@admin.post("/complete", dependencies=[Depends(same_origin)])
async def complete(
    payload: CompleteInput, request: Request, response: Response
) -> InstallationView:
    require_production()
    if not (payload.confirm_live and payload.confirm_fiscal):
        raise HTTPException(422, "Live payments and fiscalization must be confirmed")
    verified = await reauthenticate(request, payload.password)
    async with sessions() as db, db.begin():
        account = await verify_account(db, request, verified)
        row = await db.get(InstallationState, 1, with_for_update=True)
        if row is None:
            raise HTTPException(409, "Installation state missing")
        if installation_required(row):
            await lock_configuration(db, exclusive=True)
            result = await status_view(db, row, lock=True)
            blockers = approval_blockers(result)
            if blockers or result.required:
                raise HTTPException(409, "Installation prerequisites are incomplete")
            payment = await merchant_config(db)
            await verify_provider(
                "yookassa_live", payment.yookassa_shop_id, payment.yookassa_secret_key
            )
            row.completed_at = row.payments_approved_at = datetime.now(UTC)
            record(db, view(account), "installation.completed", "production")
        result = await status_view(db, row)
    response.headers["Cache-Control"] = "no-store"
    return result


router.include_router(admin)
