"""Exercise the actual production installation against a disposable migrated database.

All provider requests are patched; the production bot must be stopped before this check.
"""

import asyncio
from unittest.mock import AsyncMock, patch

import httpx

from app.auth.bootstrap import create
from app.config import settings
from app.core.installation import mark_polling_ready, read_installation, telegram_config
from app.db import engine
from app.main import app

ORIGIN = "https://lovrenta.example"
PASSWORD = "fixture-installation-ci-password"
TOKEN = "123456:fictional-fixture"


async def run() -> None:
    assert settings.deployment_mode == "production"
    assert settings.postgres_db == "svidanie_installation_ci"
    assert settings.auth_origins == ORIGIN
    assert settings.payment_mode == "yookassa_live"
    assert settings.payment_credentials_key.get_secret_value()
    await create("installation-ci-admin", PASSWORD)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as client:
        assert (await client.get("/api/installation")).json() == {"required": True}
        assert (await client.get("/api/identity/status")).status_code == 503
        assert (await client.get("/api/admin/installation")).status_code == 401
        headers = {"Origin": ORIGIN}
        login = await client.post(
            "/api/auth/login",
            headers=headers,
            json={"login": "installation-ci-admin", "password": PASSWORD},
        )
        assert login.status_code == 200
        setup = "/api/admin/installation"
        status = (await client.get(setup)).json()
        assert status["required"] and status["vault_available"] and status["legal_ready"]
        assert not status["telegram_ready"] and not status["payments_configured"]
        request = {"token": TOKEN, "password": PASSWORD, "revision": 0}
        assert (await client.put(setup + "/telegram", json=request)).status_code == 403
        with patch(
            "app.admin.installation.verify_telegram",
            new=AsyncMock(return_value=(123456, "fixture_bot")),
        ):
            saved = await client.put(setup + "/telegram", headers=headers, json=request)
        assert saved.status_code == 200, saved.status_code
        assert TOKEN not in saved.text
        assert saved.json()["telegram_configured"] and not saved.json()["telegram_ready"]
        row = await read_installation()
        assert row and row.telegram_ciphertext and TOKEN not in row.telegram_ciphertext
        assert telegram_config(row).telegram_bot_token == TOKEN
        merchant = {
            "shop_id": "123456",
            "secret_key": "live_fixture",
            "password": PASSWORD,
            "revision": 0,
        }
        with patch("app.payments.credentials_router.verify_provider", new=AsyncMock()):
            paid = await client.put(
                "/api/admin/payments/credentials/yookassa_live", headers=headers, json=merchant
            )
        assert paid.status_code == 200, paid.status_code
        assert "live_fixture" not in paid.text
        payment_status = (await client.get("/api/admin/payments/credentials")).json()
        assert payment_status["active_mode"] == "disabled"
        finish = {"password": PASSWORD, "confirm_live": True, "confirm_fiscal": True}
        assert (
            await client.post(setup + "/complete", headers=headers, json=finish)
        ).status_code == 409
        await mark_polling_ready(row.telegram_revision - 1)
        assert not (await client.get(setup)).json()["telegram_ready"]
        await mark_polling_ready(row.telegram_revision)
        assert (await client.get(setup)).json()["telegram_ready"]
        assert (
            await client.post(
                setup + "/complete", headers=headers, json={**finish, "confirm_fiscal": False}
            )
        ).status_code == 422
        assert (await client.post(setup + "/complete", json=finish)).status_code == 403
        with patch("app.admin.installation.verify_provider", new=AsyncMock()):
            complete = await client.post(setup + "/complete", headers=headers, json=finish)
        assert complete.status_code == 200, complete.status_code
        assert not complete.json()["required"]
        assert (await client.get("/api/installation")).json() == {"required": False}
        identity = (await client.get("/api/identity/status")).json()
        assert identity["telegram_enabled"] and identity["telegram_bot_username"] == "fixture_bot"
        assert (await client.get("/api/payments/config")).json()["mode"] == "yookassa_live"
        # Completed installation persists even if a credential is rotated.
        with patch(
            "app.admin.installation.verify_telegram",
            new=AsyncMock(return_value=(654321, "other_bot")),
        ):
            wrong = await client.put(
                setup + "/telegram",
                headers=headers,
                json={"token": "654321:fictional-fixture", "password": PASSWORD, "revision": 1},
            )
        assert wrong.status_code == 409
        with patch(
            "app.admin.installation.verify_telegram",
            new=AsyncMock(return_value=(123456, "fixture_bot")),
        ):
            rotated = await client.put(
                setup + "/telegram",
                headers=headers,
                json={"token": "123456:rotated-fixture", "password": PASSWORD, "revision": 1},
            )
        assert rotated.status_code == 200
        assert not rotated.json()["required"] and not rotated.json()["telegram_ready"]
        assert (await client.get("/api/installation")).json() == {"required": False}
    await engine.dispose()
    print("INSTALLATION_SMOKE_PASS")


if __name__ == "__main__":
    asyncio.run(run())
