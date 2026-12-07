"""Merchant vault integration regression, using only synthetic provider responses."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import patch
from uuid import uuid4

import httpx
from cryptography.fernet import Fernet
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import delete, select
from starlette.requests import Request

from app.admin.models import AuditEvent
from app.admin.router import verify_actor
from app.auth.bootstrap import create
from app.auth.models import Session
from app.auth.router import COOKIE, current_account, sessions
from app.auth.security import token_digest
from app.config import settings
from app.db import engine
from app.main import app
from app.payments.credentials import MerchantCredential, decrypt_key, merchant_config
from app.payments.models import PaymentOrder
from app.payments.provider import configured_mode


async def main() -> None:
    assert settings.postgres_db.startswith("lovrenta_r5_test_")
    assert (
        settings.deployment_mode == "local"
        and settings.telegram_bot_token == "synthetic-test-token"
    )
    settings.payment_mode = "yookassa_live"
    settings.payment_test_guard = "isolated-ci-only"
    settings.payment_return_origin = "https://example.invalid"
    settings.payment_credentials_key = SecretStr(Fernet.generate_key().decode("ascii"))
    settings.yookassa_shop_id = ""
    settings.yookassa_secret_key = ""
    password = "synthetic-admin-password"
    secret = "live_fixture_alpha"
    await create("merchant-fixture", password)
    path = "/api/admin/payments/credentials"
    transport = httpx.ASGITransport(app=app)
    headers = {"Origin": "http://test"}
    calls: list[tuple[str, str]] = []

    async def verify(mode: str, shop: str, value: str) -> None:
        assert value.startswith("live_")
        calls.append((mode, shop))

    async with (
        httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers) as admin,
        httpx.AsyncClient(
            transport=transport, base_url="http://test", headers=headers
        ) as anonymous,
    ):
        payload = {"shop_id": "12345", "secret_key": secret, "password": password, "revision": 0}
        assert (await anonymous.get(path)).status_code == 401
        assert (await anonymous.put(path + "/yookassa_live", json=payload)).status_code == 401
        assert (
            await admin.post(
                "/api/auth/login", json={"login": "merchant-fixture", "password": password}
            )
        ).status_code == 200
        assert (
            await admin.put(
                path + "/yookassa_live", json=payload, headers={"Origin": "https://foreign.invalid"}
            )
        ).status_code == 403
        assert (
            await admin.put(path + "/yookassa_live", json={**payload, "secret_key": "test_wrong"})
        ).status_code == 422
        assert (
            await admin.put(path + "/yookassa_live", json={**payload, "password": "wrong"})
        ).status_code == 401
        assert not calls
        with patch("app.payments.credentials_router.verify_provider", verify):
            saved = await admin.put(path + "/yookassa_live", json=payload)
            assert saved.status_code == 200, saved.status_code
            assert saved.json()["revision"] == 1 and secret not in saved.text
            assert saved.headers["cache-control"] == "no-store"
            status = await admin.get(path)
            assert status.json()["active_mode"] == "disabled"
            assert [row["mode"] for row in status.json()["shops"]] == ["yookassa_live"]
            assert secret not in status.text and "ciphertext" not in status.text
            assert (await admin.put(path + "/yookassa_live", json=payload)).status_code == 409
            async with sessions() as db, db.begin():
                row = await db.get(MerchantCredential, "yookassa_live")
                assert row is not None and secret not in row.ciphertext
                assert decrypt_key(row) == secret
                audit = await db.scalar(
                    select(AuditEvent).where(AuditEvent.action == "payments.credentials.updated")
                )
                assert audit is not None and secret not in audit.detail
                now = datetime.now(UTC)
                db.add(
                    PaymentOrder(
                        id=uuid4(),
                        invitation_id=uuid4(),
                        creator_id=uuid4(),
                        invitation_revision=1,
                        amount_minor=40000,
                        label="Fixture",
                        mode="yookassa_live",
                        shop_id="12345",
                        return_url="https://example.invalid/account",
                        status="pending",
                        created_at=now,
                        updated_at=now,
                    )
                )
            assert (
                await admin.put(
                    path + "/yookassa_live", json={**payload, "revision": 1, "shop_id": "99999"}
                )
            ).status_code == 409
            rotated = await admin.put(
                path + "/yookassa_live",
                json={**payload, "revision": 1, "secret_key": "live_fixture_beta"},
            )
            assert rotated.status_code == 200 and rotated.json()["revision"] == 2
            runtime = await merchant_config()
            assert runtime.yookassa_secret_key == "live_fixture_beta"
            assert configured_mode(runtime) == "disabled"
            # Capture an authenticated principal, revoke its session, then attempt a write.
            token = admin.cookies.get(COOKIE)
            assert token is not None
            req = Request(
                {"type": "http", "headers": [(b"cookie", (COOKIE + "=" + token).encode())]}
            )
            actor = await current_account(req)
            assert actor.session_hash is not None and "session_hash" not in actor.model_dump()
            async with sessions() as db, db.begin():
                await db.execute(delete(Session).where(Session.token_hash == token_digest(token)))
            async with sessions() as db, db.begin():
                try:
                    await verify_actor(db, actor)
                except HTTPException as exc:
                    assert exc.status_code == 401
                else:
                    raise AssertionError("Revoked session accepted")
            assert (await admin.get(path)).status_code == 401
        # No fallback to the environment if ciphertext cannot be decrypted.
        settings.payment_credentials_key = SecretStr(Fernet.generate_key().decode("ascii"))
        assert (await merchant_config()).payment_mode == "disabled"
    await engine.dispose()
    print("MERCHANT_VAULT_SMOKE_PASS")


if __name__ == "__main__":
    asyncio.run(main())
