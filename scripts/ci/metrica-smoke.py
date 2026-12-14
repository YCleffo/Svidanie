"""Metrica integration smoke test: disposable DB and fake Yandex transport only."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs

import httpx
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import select

from app.admin import metrica
from app.auth.bootstrap import create
from app.auth.router import sessions
from app.config import settings
from app.db import engine
from app.main import app


async def main() -> None:
    assert settings.postgres_db.startswith("lovrenta_r8_test_"), "Use a disposable database"
    settings.metrica_client_id = ""
    settings.metrica_client_secret = SecretStr("")
    settings.metrica_encryption_key = SecretStr(Fernet.generate_key().decode())
    await create("metrica-smoke-admin", "test-only-metrica-password")
    challenge = ""
    counts = {"reports": 0, "tokens": 0}
    real_client = httpx.AsyncClient
    opaque_secret = "synthetic\u2013secret\u200b:fixture"

    def provider(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth.yandex.ru":
            assert request.url.path == "/token"
            form = parse_qs(request.content.decode())
            if form["client_id"] == ["pkce-only-client"]:
                assert "client_secret" not in form
                assert form["grant_type"] == ["authorization_code"]
            else:
                assert form["client_id"] == ["synthetic-client"]
                assert form["client_secret"] == [opaque_secret]
            if form["grant_type"] == ["authorization_code"]:
                if form["code"] == ["expired-code"]:
                    return httpx.Response(
                        400,
                        json={"error": "invalid_grant", "error_description": "private-diagnostic"},
                    )
                assert form["code"] == ["test-verification-code"]
                assert metrica.pkce_challenge(form["code_verifier"][0]) == challenge
            else:
                assert form["grant_type"] == ["refresh_token"]
                assert form["refresh_token"] == ["synthetic-refresh"]
            counts["tokens"] += 1
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-access",
                    "refresh_token": "synthetic-refresh",
                    "expires_in": 3600,
                    "scope": "metrika:read",
                },
            )
        assert request.url.host == "api-metrika.yandex.net"
        assert request.headers["Authorization"] == "OAuth synthetic-access"
        if request.url.path == "/management/v1/counters":
            return httpx.Response(
                200, json={"counters": [{"id": 123, "name": "Synthetic", "site": "test.example"}]}
            )
        if request.url.path == "/management/v1/counter/123/goals":
            return httpx.Response(200, json={"goals": [{"id": 42, "name": "Synthetic goal"}]})
        assert request.url.path == "/stat/v1/data"
        assert request.url.params["ids"] == "123"
        counts["reports"] += 1
        metrics = request.url.params["metrics"].split(",")
        dimension = request.url.params.get("dimensions", "")
        label = (
            "/invite/private-token?secret=value" if dimension == "ym:pv:URLPathFull" else "Sample"
        )
        if "goal42" in metrics[0]:
            totals = [12, 8, 2.5]
        else:
            totals = [float(index + 1) for index in range(len(metrics))]
        rows = [{"dimensions": [{"name": label}], "metrics": totals}] if dimension else []
        return httpx.Response(
            200,
            json={
                "totals": totals,
                "data": rows,
                "total_rows": len(rows),
                "sampled": False,
                "sample_share": 1.0,
            },
        )

    def provider_client(**_: object) -> httpx.AsyncClient:
        return real_client(transport=httpx.MockTransport(provider))

    transport = httpx.ASGITransport(app=app)
    headers = {"Origin": "http://test"}
    login = {"login": "metrica-smoke-admin", "password": "test-only-metrica-password"}
    async with (
        real_client(transport=transport, base_url="http://test") as client,
        real_client(transport=transport, base_url="http://test") as second,
    ):
        prefix = "/api/admin/metrica"
        assert (await client.get(prefix + "/status")).status_code == 401
        assert (
            await client.post("/api/auth/login", json=login, headers=headers)
        ).status_code == 200
        assert (
            await second.post("/api/auth/login", json=login, headers=headers)
        ).status_code == 200
        initial = await client.get(prefix + "/status")
        assert initial.status_code == 200 and not initial.json()["configured"]
        assert initial.json()["vault_available"]
        payload = {
            "client_id": " synthetic-client\n",
            "client_secret": " " + opaque_secret + "\t",
            "password": login["password"],
        }
        assert (await client.put(prefix + "/oauth", json=payload)).status_code == 403
        assert (
            await client.put(
                prefix + "/oauth",
                json={**payload, "password": "incorrect-password"},
                headers=headers,
            )
        ).status_code == 401
        saved = await client.put(prefix + "/oauth", json=payload, headers=headers)
        assert saved.status_code == 200, saved.status_code
        assert saved.json()["configured"] and saved.json()["client_id"] == "synthetic-client"
        assert "client_secret" not in saved.json() and opaque_secret not in saved.text
        async with sessions() as db:
            row = await metrica.integration(db)
            assert row.oauth_client_secret and opaque_secret not in row.oauth_client_secret
            assert metrica.oauth_credentials(row) == ("synthetic-client", opaque_secret)
        initial = await client.get(prefix + "/status")
        assert initial.json()["configured"]
        assert not initial.json()["connected"]
        assert (await client.post(prefix + "/connect")).status_code == 403
        connect = await client.post(prefix + "/connect", headers=headers)
        assert connect.status_code == 200, connect.text
        authorize = httpx.URL(connect.json()["url"])
        assert authorize.host == "oauth.yandex.ru"
        assert authorize.params["scope"] == "metrika:read"
        assert authorize.params["code_challenge_method"] == "S256"
        challenge = authorize.params["code_challenge"]
        assert "client_secret" not in authorize.params
        code = {"code": "test-verification-code"}
        with patch("app.admin.metrica.httpx.AsyncClient", new=provider_client):
            assert (
                await second.post(prefix + "/exchange", json=code, headers=headers)
            ).status_code == 409
            expired = await client.post(
                prefix + "/exchange", json={"code": "expired-code"}, headers=headers
            )
            assert expired.status_code == 409
            assert expired.json() == {"detail": "Yandex rejected the OAuth grant"}
            exchanged = await client.post(prefix + "/exchange", json=code, headers=headers)
            assert exchanged.status_code == 200, exchanged.text
            assert exchanged.json()["connected"] and exchanged.json()["can_refresh"]
            assert (
                "synthetic-access" not in exchanged.text
                and "synthetic-refresh" not in exchanged.text
            )
            assert (
                await client.post(prefix + "/exchange", json=code, headers=headers)
            ).status_code == 409
            async with sessions() as db:
                row = await db.scalar(select(metrica.MetricaIntegration))
                assert row is not None and row.access and row.refresh
                assert "synthetic-access" not in row.access
                assert metrica.decrypt(row.access) == "synthetic-access"
                assert not row.pending_verifier
            counters = await client.get(prefix + "/counters")
            assert counters.status_code == 200 and counters.json()[0]["id"] == 123
            assert (
                await client.put(prefix + "/counter", json={"counter_id": "999"}, headers=headers)
            ).status_code == 422
            selected = await client.put(
                prefix + "/counter", json={"counter_id": "123"}, headers=headers
            )
            assert selected.status_code == 200 and selected.json()["counter_id"] == "123"
            today = datetime.now(UTC).date()
            query = {"start": (today - timedelta(days=6)).isoformat(), "end": today.isoformat()}
            overview = await client.get(prefix + "/report/overview", params=query)
            assert overview.status_code == 200, overview.text
            assert len(overview.json()["totals"]) == 8
            before = counts["reports"]
            assert (await client.get(prefix + "/report/overview", params=query)).status_code == 200
            assert counts["reports"] == before
            assert (
                await client.get(prefix + "/report/overview", params={**query, "force": "true"})
            ).status_code == 200
            assert counts["reports"] == before + 1
            for kind in ["timeseries", "pages", *metrica.DIMENSIONS]:
                report = await client.get(prefix + "/report/" + kind, params=query)
                assert report.status_code == 200, f"{kind}: {report.text}"
                if kind == "pages":
                    assert report.json()["rows"][0]["label"] == "/invite/…"
            goals = await client.get(prefix + "/report/goals", params=query)
            assert goals.status_code == 200, goals.text
            assert goals.json()["rows"][0]["values"] == [12, 8, 2.5]
            assert (
                await client.get(prefix + "/report/not-a-report", params=query)
            ).status_code == 404
            assert (
                await client.get(
                    prefix + "/report/overview",
                    params={"start": "2020-01-01", "end": today.isoformat()},
                )
            ).status_code == 422
            async with sessions() as db, db.begin():
                row = await metrica.integration(db, lock=True)
                row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            assert (await client.get(prefix + "/counters")).status_code == 200
            assert counts["tokens"] == 2
            # Rotate credentials: current OAuth grant and selected counter must disappear.
            rotated = await client.put(
                prefix + "/oauth",
                json={**payload, "client_secret": "rotated-fixture"},
                headers=headers,
            )
            assert rotated.status_code == 200 and not rotated.json()["connected"]
            assert rotated.json()["counter_id"] is None and "rotated-fixture" not in rotated.text
            assert (await client.post(prefix + "/disconnect", headers=headers)).status_code == 200
            assert (await client.get(prefix + "/report/overview", params=query)).status_code == 409
            async with sessions() as db:
                row = await metrica.integration(db)
                assert row.access is None and row.refresh is None and row.counter_id is None
            pkce = await client.put(
                prefix + "/oauth",
                json={"client_id": "pkce-only-client", "password": login["password"]},
                headers=headers,
            )
            assert pkce.status_code == 200 and pkce.json()["configured"]
            async with sessions() as db:
                row = await metrica.integration(db)
                assert row.oauth_client_secret is None
            connect = await client.post(prefix + "/connect", headers=headers)
            assert connect.status_code == 200
            challenge = httpx.URL(connect.json()["url"]).params["code_challenge"]
            exchanged = await client.post(prefix + "/exchange", json=code, headers=headers)
            assert exchanged.status_code == 200 and exchanged.json()["connected"]
            assert not exchanged.json()["can_refresh"]
            async with sessions() as db, db.begin():
                row = await metrica.integration(db, lock=True)
                row.expires_at = datetime.now(UTC) + timedelta(seconds=45)
            assert (await client.get(prefix + "/counters")).status_code == 200
            async with sessions() as db, db.begin():
                row = await metrica.integration(db, lock=True)
                row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            expired = await client.get(prefix + "/counters")
            assert expired.status_code == 409 and counts["tokens"] == 3
        assert (await client.get("/api/legal/offer")).status_code == 200
    await engine.dispose()
    print(
        "R8_SMOKE_PASS: admin auth, CSRF, session-bound PKCE, encryption, counter ACL, reports, cache, refresh, disconnect, R7 migration"
    )


if __name__ == "__main__":
    asyncio.run(main())
