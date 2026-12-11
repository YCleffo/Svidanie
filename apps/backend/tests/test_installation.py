from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy.exc import SQLAlchemyError

from app.admin import installation as admin
from app.config import Settings, settings
from app.core import installation_gate as gate
from app.core.installation import (
    InstallationState,
    encrypt_token,
    installation_required,
    polling_ready,
    telegram_config,
    telegram_context,
    telegram_settings,
)
from app.payments import credentials
from app.payments.provider import configured_mode
from bot import main as bot_main


def production() -> Settings:
    return Settings(
        deployment_mode="production",
        auth_origins="https://lovrenta.example",
        payment_return_origin="https://lovrenta.example",
        payment_credentials_key=SecretStr(Fernet.generate_key().decode("ascii")),
        payment_mode="yookassa_live",
        auth_cookie_secure=True,
        telegram_bot_token="123456:legacy-fixture",
        telegram_auth_enabled=True,
    )


def state(config: Settings) -> InstallationState:
    return InstallationState(
        id=1,
        telegram_id=123456,
        telegram_username="fixture_bot",
        telegram_ciphertext=encrypt_token(config, 123456, "fixture_bot", "123456:fixture-token"),
        telegram_revision=2,
        bot_ready_revision=2,
        bot_seen_at=datetime.now(UTC),
    )


def test_installation_is_mandatory_and_token_is_bound() -> None:
    config = production()
    row = state(config)
    assert installation_required(None, config)
    assert installation_required(row, config)
    assert not installation_required(None, Settings(deployment_mode="local"))
    assert not telegram_config(None, config).telegram_auth_enabled
    assert row.telegram_ciphertext and "fixture-token" not in row.telegram_ciphertext
    configured = telegram_config(row, config)
    assert configured.telegram_bot_token == "123456:fixture-token"
    assert configured.bot_enabled and configured.telegram_auth_enabled
    row.completed_at = datetime.now(UTC)
    assert installation_required(row, config)
    row.payments_approved_at = row.completed_at
    assert not installation_required(row, config)
    row.telegram_username = "different_bot"
    assert not telegram_config(row, config).telegram_auth_enabled


def test_polling_requires_fresh_matching_revision() -> None:
    row = state(production())
    assert polling_ready(row)
    row.telegram_revision += 1
    assert not polling_ready(row)
    row.bot_ready_revision = row.telegram_revision
    row.bot_seen_at = datetime.now(UTC) - timedelta(minutes=3)
    assert not polling_ready(row)


def test_scoped_telegram_does_not_change_base_settings() -> None:
    config = production()
    scoped = telegram_config(state(config), config)
    old = telegram_settings()
    token = telegram_context.set(scoped)
    try:
        assert telegram_settings().telegram_bot_token == "123456:fixture-token"
        assert settings is not scoped
    finally:
        telegram_context.reset(token)
    assert telegram_settings() is old


@pytest.mark.anyio
async def test_production_public_api_gate(
    asgi_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "deployment_mode", "production")
    row = state(production())
    monkeypatch.setattr(gate, "read_installation", AsyncMock(return_value=row))
    monkeypatch.setattr(admin, "read_installation", AsyncMock(return_value=row))
    assert (await asgi_client.get("/api/installation")).json() == {
        "required": True,
        "preview": False,
    }
    for path in (
        "/api/identity/status",
        "/api/payments/config",
        "/api/catalog",
        "/api/legal/offer",
        "/api/public/invitations/fixture",
        "/api/openapi.json",
    ):
        response = await asgi_client.get(path)
        assert response.status_code == 503
        assert response.headers["X-Installation-Required"] == "true"
    assert (await asgi_client.post("/api/payments/webhook", json={})).status_code == 503
    assert (await asgi_client.get("/api/admin/installation")).status_code == 401
    assert (await asgi_client.post("/api/admin/installation/complete", json={})).status_code in (
        401,
        403,
    )
    assert (await asgi_client.get("/api/health")).status_code == 200
    row.public_since = datetime.now(UTC)
    assert (await asgi_client.get("/api/installation")).json() == {
        "required": False,
        "preview": True,
    }
    assert (await asgi_client.get("/api/identity/status")).status_code == 200
    row.completed_at = row.payments_approved_at = datetime.now(UTC)
    assert (await asgi_client.get("/api/installation")).json() == {
        "required": False,
        "preview": False,
    }


@pytest.mark.anyio
async def test_installation_database_failure_fails_closed(
    asgi_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "deployment_mode", "production")
    monkeypatch.setattr(gate, "read_installation", AsyncMock(side_effect=SQLAlchemyError))
    response = await asgi_client.get("/api/identity/status")
    assert response.status_code == 503
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.anyio
async def test_production_payment_activation_requires_persistent_approval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = production().model_copy(
        update={
            "yookassa_shop_id": "123",
            "yookassa_secret_key": "live_fixture",
        }
    )
    monkeypatch.setattr(credentials, "settings", config)
    row = state(config)
    monkeypatch.setattr(credentials, "read_installation", AsyncMock(return_value=row))
    monkeypatch.setattr(credentials, "merchant_config", AsyncMock(return_value=config))
    from sqlalchemy.ext.asyncio import AsyncSession

    async with AsyncSession() as db:
        assert configured_mode(await credentials.runtime_config(db)) == "disabled"
        row.public_since = datetime.now(UTC)
        assert configured_mode(await credentials.runtime_config(db)) == "disabled"
        row.completed_at = row.payments_approved_at = datetime.now(UTC)
        assert configured_mode(await credentials.runtime_config(db)) == "yookassa_live"
        monkeypatch.setattr(
            credentials,
            "merchant_config",
            AsyncMock(return_value=config.model_copy(update={"payment_mode": "disabled"})),
        )
        assert configured_mode(await credentials.runtime_config(db)) == "disabled"


@pytest.mark.anyio
async def test_bot_watcher_stops_outdated_polling(monkeypatch: pytest.MonkeyPatch) -> None:
    row = state(production())
    row.completed_at = row.payments_approved_at = row.public_since = datetime.now(UTC)
    monkeypatch.setattr(bot_main, "read_installation", AsyncMock(return_value=row))
    monkeypatch.setattr(bot_main.asyncio, "sleep", AsyncMock())
    from aiogram import Dispatcher

    dispatcher = Dispatcher()
    stop = AsyncMock()
    monkeypatch.setattr(dispatcher, "stop_polling", stop)
    await bot_main.watch_revision(dispatcher, row.telegram_revision - 1)
    stop.assert_awaited_once()
