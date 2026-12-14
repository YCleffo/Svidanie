"""Exercise account recovery only in a disposable database."""

import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID

import httpx
from sqlalchemy import func, select

from app.auth.bootstrap import create
from app.auth.models import Account
from app.auth.router import sessions
from app.auth.security import token_digest
from app.config import settings
from app.db import engine
from app.identity.models import Creator, CreatorSession
from app.main import app


async def main() -> None:
    assert settings.postgres_db.startswith("lovrenta_r12_test_")
    primary, original, replacement = (secrets.token_urlsafe(24) for _ in range(3))
    await create("recovery-owner", primary)
    await create("recovery-target", original)
    transport = httpx.ASGITransport(app=app)
    headers = {"Origin": "http://test"}
    async with (
        httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers) as owner,
        httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers) as target,
        httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers) as second,
    ):
        assert (
            await owner.post(
                "/api/auth/login", json={"login": "recovery-owner", "password": primary}
            )
        ).is_success
        assert (
            await target.post(
                "/api/auth/login", json={"login": "recovery-target", "password": original}
            )
        ).is_success
        rows = (await owner.get("/api/admin/accounts")).json()["items"]
        row = next(item for item in rows if item["login"] == "recovery-target")
        path = "/api/admin/accounts/" + row["id"]
        body = {"current_password": primary}
        assert (
            await owner.post(path + "/reset-password", json={"current_password": "wrong"})
        ).status_code == 401
        assert (
            await owner.post(
                path + "/reset-password", json=body, headers={"Origin": "https://invalid.example"}
            )
        ).status_code == 403
        own = next(item for item in rows if item["login"] == "recovery-owner")
        assert (
            await owner.request("DELETE", "/api/admin/accounts/" + own["id"], json=body)
        ).status_code == 409
        result = await owner.post(path + "/reset-password", json=body)
        assert result.is_success and result.headers["cache-control"] == "no-store"
        issued = result.json()["temporary_password"]
        assert result.json()["delivery"] == "screen"
        assert (await target.get("/api/auth/me")).status_code == 401
        session = await target.get("/api/auth/session")
        assert session.status_code == 200 and session.json() is None
        assert (
            await target.post(
                "/api/auth/login", json={"login": "recovery-target", "password": issued}
            )
        ).json()["must_change_password"]
        assert (await target.get("/api/admin/accounts")).status_code == 403
        assert (await target.get("/api/auth/telegram")).status_code == 403
        assert (
            await second.post(
                "/api/auth/login", json={"login": "recovery-target", "password": issued}
            )
        ).json()["must_change_password"]
        change = {"current_password": issued, "new_password": replacement}
        responses = await asyncio.gather(
            target.post("/api/auth/change-password", json=change),
            second.post("/api/auth/change-password", json=change),
        )
        assert sorted(response.status_code for response in responses) == [200, 401]
        assert (await target.get("/api/auth/me")).status_code == 401
        assert not (
            await target.post(
                "/api/auth/login", json={"login": "recovery-target", "password": replacement}
            )
        ).json()["must_change_password"]
        assert (await target.get("/api/admin/accounts")).is_success
        expired = (await owner.post(path + "/reset-password", json=body)).json()[
            "temporary_password"
        ]
        assert (
            await target.post(
                "/api/auth/login", json={"login": "recovery-target", "password": expired}
            )
        ).is_success
        async with sessions() as db, db.begin():
            account = await db.get(Account, UUID(row["id"]))
            assert account is not None
            account.password_reset_until = datetime.now(UTC) - timedelta(seconds=1)
        assert (await target.get("/api/auth/me")).status_code == 401
        assert (
            await target.post(
                "/api/auth/login", json={"login": "recovery-target", "password": expired}
            )
        ).status_code == 401
        issued_again = (await owner.post(path + "/reset-password", json=body)).json()[
            "temporary_password"
        ]
        assert (
            await target.post(
                "/api/auth/login", json={"login": "recovery-target", "password": issued_again}
            )
        ).is_success
        session = await target.get("/api/auth/session")
        assert session.status_code == 200 and session.json()["must_change_password"]
        assert (
            await target.post(
                "/api/auth/change-password",
                json={"current_password": issued_again, "new_password": replacement},
            )
        ).is_success
        assert (
            await target.post(
                "/api/auth/login", json={"login": "recovery-target", "password": replacement}
            )
        ).is_success
        async with sessions() as db, db.begin():
            account = await db.get(Account, UUID(row["id"]))
            assert account is not None
            account.telegram_id = 42
        bot = MagicMock()
        bot.__aenter__ = AsyncMock(return_value=bot)
        bot.__aexit__ = AsyncMock(return_value=False)
        bot.send_message = AsyncMock(side_effect=RuntimeError("transport unavailable"))
        with patch("app.admin.router.make_bot", return_value=bot):
            assert (await owner.post(path + "/reset-password", json=body)).status_code == 503
        assert (await target.get("/api/auth/me")).is_success
        bot.send_message = AsyncMock()
        with patch("app.admin.router.make_bot", return_value=bot):
            delivered = await owner.post(path + "/reset-password", json=body)
        assert delivered.is_success
        assert delivered.json()["delivery"] == "telegram"
        assert delivered.json()["temporary_password"] is None
        bot.send_message.assert_awaited_once()
        assert bot.send_message.call_args.args[0] == 42
        assert bot.send_message.call_args.kwargs["protect_content"]
        async with sessions() as db, db.begin():
            account = await db.get(Account, UUID(row["id"]))
            assert account is not None and account.password_reset_until is not None
            account.password_reset_until = datetime.now(UTC) - timedelta(seconds=1)
        assert (await owner.request("DELETE", path, json=body)).status_code == 204
        assert (await target.get("/api/auth/me")).status_code == 401
        audit = (await owner.get("/api/admin/audit")).text
        assert "account.password_reset" in audit and "account.password_changed" in audit
        assert issued not in audit
        assert (
            await owner.put(
                "/api/admin/accounts/" + own["id"],
                json={"login": "recovery-renamed", "current_password": primary},
            )
        ).is_success
        assert (await owner.get("/api/auth/me")).status_code == 401
        assert (
            await owner.post(
                "/api/auth/login", json={"login": "recovery-renamed", "password": primary}
            )
        ).is_success
        # This database is disposable; no existing users or real sessions are touched.
        async with sessions() as db, db.begin():
            one = Creator(telegram_id=10001, display_name="Alpha fixture", username="alpha_fixture")
            two = Creator(telegram_id=10002, display_name="Beta fixture", username=None)
            db.add_all([one, two])
            await db.flush()
            one_id, two_id = one.id, two.id
            for creator_id in (one_id, one_id, two_id):
                db.add(
                    CreatorSession(
                        creator_id=creator_id,
                        token_hash=token_digest(secrets.token_urlsafe(32)),
                        expires_at=datetime.now(UTC) + timedelta(hours=1),
                    )
                )
        listing = (await owner.get("/api/admin/creators", params={"q": "@ALPHA_fixture"})).json()
        assert listing["total"] == 1 and listing["items"][0]["id"] == str(one_id)
        assert listing["items"][0]["username"] == "alpha_fixture"
        assert listing["items"][0]["active_sessions"] == 2
        assert "telegram_id" not in listing["items"][0]
        assert (await owner.get("/api/admin/creators", params={"q": "beta"})).json()["total"] == 1
        assert (await owner.get("/api/admin/creators", params={"q": str(two_id)})).json()[
            "total"
        ] == 1
        assert (await owner.get("/api/admin/creators", params={"q": "%"})).json()["total"] == 0
        bulk = "/api/admin/creators/revoke-sessions"
        assert (
            await owner.post(bulk, json=body, headers={"Origin": "https://evil.invalid"})
        ).status_code == 403
        assert (await owner.post(bulk, json={"current_password": "wrong"})).status_code == 401
        async with sessions() as db:
            assert await db.scalar(select(func.count()).select_from(CreatorSession)) == 3
        assert (
            await owner.post("/api/admin/creators/" + str(one_id) + "/revoke-sessions")
        ).status_code == 204
        assert (await owner.post(bulk, json=body)).json() == {"revoked": 1}
        assert (await owner.post(bulk, json=body)).json() == {"revoked": 0}
        assert (await owner.get("/api/auth/me")).is_success
        async with sessions() as db:
            assert await db.scalar(select(func.count()).select_from(CreatorSession)) == 0
            assert await db.scalar(select(func.count()).select_from(Creator)) == 2
        audit = (await owner.get("/api/admin/audit")).text
        assert "creator.all_sessions_revoked" in audit and "alpha_fixture" not in audit
    await engine.dispose()
    print("ADMIN_RESET_SMOKE_PASS")


asyncio.run(main())
