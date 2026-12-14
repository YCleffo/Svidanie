"""Exercise the actual production installation against a disposable migrated database.

All provider requests are patched; the production bot must be stopped before this check.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx

from app.auth.bootstrap import create
from app.auth.router import sessions
from app.auth.security import new_token, token_digest
from app.config import settings
from app.core.installation import mark_polling_ready, read_installation, telegram_config
from app.db import engine
from app.identity.models import Creator, CreatorSession
from app.identity.router import COOKIE
from app.main import app

ORIGIN = "https://lovrenta.example"
PASSWORD = "fixture-installation-ci-password"
TOKEN = "123456:fictional-fixture"


async def verify_checkout_closed() -> None:
    creator_id = uuid4()
    web_token, miniapp_token = new_token(), new_token()
    async with sessions() as db, db.begin():
        db.add(Creator(id=creator_id, telegram_id=987654, display_name="Payment fixture"))
        await db.flush()
        db.add_all(
            [
                CreatorSession(
                    token_hash=token_digest(token),
                    creator_id=creator_id,
                    miniapp=miniapp,
                    expires_at=datetime.now(UTC) + timedelta(minutes=5),
                )
                for token, miniapp in ((web_token, False), (miniapp_token, True))
            ]
        )
    headers = {"Origin": ORIGIN}
    payload = {"invitation_id": str(uuid4()), "revision": 1, "tariff_revision": 1}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=ORIGIN, cookies={COOKIE: web_token}
    ) as creator:
        assert (await creator.get("/api/identity/me")).status_code == 200
        denied = await creator.post("/api/payments/checkout", json=payload, headers=headers)
        assert denied.status_code == 503
        gift = await creator.post(
            "/api/payments/gifts/checkout",
            json={"order_id": str(uuid4()), "tariff_revision": 1},
            headers=headers,
        )
        assert gift.status_code == 503
        assert (await creator.get("/api/payments/orders")).json() == []
        creator.cookies.set(COOKIE, miniapp_token)
        with patch.object(settings, "telegram_stars_enabled", True):
            assert not (await creator.get("/api/payments/stars/config")).json()["available"]
            denied = await creator.post(
                "/api/payments/checkout", json={**payload, "currency": "XTR"}, headers=headers
            )
            assert denied.status_code == 403


async def run() -> None:
    assert settings.deployment_mode == "production"
    assert settings.postgres_db == "svidanie_installation_ci"
    assert settings.auth_origins == ORIGIN
    assert settings.payment_mode == "yookassa_live"
    assert settings.payment_credentials_key.get_secret_value()
    await create("installation-ci-admin", PASSWORD)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as client:
        assert (await client.get("/api/installation")).json() == {
            "required": True,
            "preview": False,
        }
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
        assert status["required"] and status["vault_available"] and not status["legal_ready"]
        assert not status["telegram_ready"] and not status["payments_configured"]
        public_request = {"password": PASSWORD}
        assert (
            await client.post(setup + "/public-preview", json=public_request)
        ).status_code == 403
        assert (
            await client.post(setup + "/public-preview", headers=headers, json=public_request)
        ).status_code == 409
        executor = (await client.get("/api/admin/executor")).json()
        legal_details = {
            "revision": executor["revision"],
            "legal_type": "self_employed",
            "legal_name": "Fixture Operator",
            "inn": "500100732259",
            "legal_address": "Fixture address",
            "phone": "+7 (900) 000-00-00",
            "email": "operator@example.invalid",
            "website": ORIGIN,
        }
        assert (
            await client.put("/api/admin/executor", json=legal_details, headers=headers)
        ).status_code == 200
        for slug in ("offer", "privacy", "consent", "cookies"):
            endpoint = f"/api/admin/legal/{slug}"
            template = await client.get(endpoint + "/template")
            assert template.status_code == 200
            draft = await client.post(endpoint, json=template.json(), headers=headers)
            assert draft.status_code == 201
            result = await client.post(endpoint + f"/{draft.json()['id']}/publish", headers=headers)
            assert result.status_code == 200 and result.json()["published_html"]
        public = await client.post(setup + "/public-preview", headers=headers, json=public_request)
        assert public.status_code == 200
        assert not public.json()["required"] and public.json()["preview"]
        assert (await client.get("/api/installation")).json() == {
            "required": False,
            "preview": True,
        }
        assert (await client.get("/api/payments/config")).json()["mode"] == "disabled"
        assert not (await client.get("/api/payments/stars/config")).json()["available"]
        assert (await client.get("/api/legal/offer")).status_code == 200
        # The public storefront is indexable without payment approval when SEO is enabled.
        async with httpx.AsyncClient(base_url="http://frontend:3000", timeout=15) as web:
            for path in (
                "/",
                "/date",
                "/constructor",
                "/purchase",
                "/offer",
                "/privacy",
                "/support",
            ):
                page = await web.get(path)
                assert page.status_code == 200, (path, page.status_code)
                if path in {"/", "/date"}:
                    assert "X-Robots-Tag" not in page.headers
                    assert 'name="robots" content="index, follow"' in page.text
                    assert f'rel="canonical" href="{ORIGIN}{path}"' in page.text
                else:
                    assert "noindex" in page.headers["X-Robots-Tag"]
                if path == "/offer":
                    assert "Fixture Operator" in page.text
                if path == "/purchase":
                    assert "Приём платежей временно недоступен" in page.text
            robots = await web.get("/robots.txt")
            assert robots.status_code == 200 and "Disallow: /\n" not in robots.text
            assert f"Sitemap: {ORIGIN}/sitemap.xml" in robots.text
            sitemap = await web.get("/sitemap.xml")
            assert sitemap.status_code == 200 and "X-Robots-Tag" not in sitemap.headers
            assert f"<loc>{ORIGIN}/date</loc>" in sitemap.text
            assert "/constructor" not in sitemap.text and "/invite/" not in sitemap.text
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
        assert not (await client.get("/api/payments/config")).json()["available"]
        await verify_checkout_closed()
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
        assert (await client.get("/api/installation")).json() == {
            "required": False,
            "preview": False,
        }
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
        assert (await client.get("/api/installation")).json() == {
            "required": False,
            "preview": False,
        }
    await engine.dispose()
    print("INSTALLATION_SMOKE_PASS")


if __name__ == "__main__":
    asyncio.run(run())
