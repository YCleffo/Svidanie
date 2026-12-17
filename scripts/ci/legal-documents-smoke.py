"""Exercise legal publishing against a disposable migrated database."""

import asyncio
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import func, select

from app.admin.models import AuditEvent
from app.auth.bootstrap import create
from app.auth.router import sessions
from app.config import settings
from app.db import engine
from app.legal import sanitize_html
from app.main import app


async def main() -> None:
    assert settings.postgres_db.startswith("lovrenta_r7_test_"), "Use a disposable database"
    await create("legal-smoke-admin", "test-only-legal-password")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        for slug in ("offer", "privacy", "cookies", "consent"):
            response = await client.get(f"/api/legal/{slug}")
            assert response.status_code == 200, response.text
            assert response.json()["body"]
        initial = (await client.get("/api/legal/offer")).json()
        assert "Проект документа" in initial["notice"]
        assert initial["legacy"] and "[[" not in initial["body"]
        assert (await client.get("/api/admin/legal/offer")).status_code == 401
        assert (await client.get("/api/admin/executor")).status_code == 401
        headers = {"Origin": "http://test"}
        response = await client.post(
            "/api/auth/login",
            json={"login": "legal-smoke-admin", "password": "test-only-legal-password"},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        today = datetime.now(UTC).date()
        payload = {
            "title": "Test revision",
            "notice": "Test only",
            "body": '<h2>[[legal_name]]</h2><p>[[tariff]]</p><script>drop</script><a href="javascript:blocked">Link</a>',
            "effective_on": today.isoformat(),
        }
        assert (await client.post("/api/admin/legal/offer", json=payload)).status_code == 403
        draft = await client.post("/api/admin/legal/offer", json=payload, headers=headers)
        assert draft.status_code == 201, draft.text
        row = draft.json()
        assert row["published_at"] is None
        assert row["body"] == "<h2>[[legal_name]]</h2><p>[[tariff]]</p><a>Link</a>"
        assert (await client.get("/api/legal/offer")).json()["id"] == initial["id"]
        response = await client.post(
            f"/api/admin/legal/privacy/{row['id']}/publish", headers=headers
        )
        assert response.status_code == 404
        response = await client.post(f"/api/admin/legal/offer/{row['id']}/publish", headers=headers)
        assert response.status_code == 422 and "legal_name" in response.json()["detail"]["missing"]
        current = (await client.get("/api/admin/executor")).json()
        fields = {
            "legal_type": "self_employed",
            "legal_name": "<Example & Operator>",
            "inn": "500100732259",
            "legal_address": "Test address",
            "phone": "+7 (900) 000-00-00",
            "email": "legal@example.invalid",
            "support_telegram": "@fixture_support",
            "website": "https://lovrenta.ru",
            "revision": current["revision"],
        }
        assert (await client.put("/api/admin/executor", json=fields)).status_code == 403
        results = await asyncio.gather(
            client.put("/api/admin/executor", json=fields, headers=headers),
            client.put("/api/admin/executor", json=fields, headers=headers),
        )
        assert sorted(item.status_code for item in results) == [200, 409]
        executor = (await client.get("/api/admin/executor")).json()
        assert executor["ready"]
        brand = (await client.get("/api/branding")).json()
        assert (
            brand["contactEmail"] == fields["email"]
            and brand["supportTelegram"] == "fixture_support"
        )
        assert "executor" not in brand and "inn" not in brand
        invalid = await client.put(
            "/api/admin/executor",
            json={**fields, "email": "bad", "revision": executor["revision"]},
            headers=headers,
        )
        assert invalid.status_code == 422 and invalid.json()["detail"][0]["loc"] == [
            "body",
            "email",
        ]
        preview = await client.post("/api/admin/legal/offer/preview", json=payload, headers=headers)
        assert preview.status_code == 200 and not preview.json()["missing"]
        stale = await client.post(
            f"/api/admin/legal/offer/{row['id']}/publish",
            json={"fingerprint": "0" * 64},
            headers=headers,
        )
        assert stale.status_code == 409
        unknown = await client.post(
            "/api/admin/legal/offer",
            json={**payload, "body": "<p>[[does_not_exist]]</p>"},
            headers=headers,
        )
        assert unknown.status_code == 201
        rejected = await client.post(
            f"/api/admin/legal/offer/{unknown.json()['id']}/publish", headers=headers
        )
        assert rejected.status_code == 422 and rejected.json()["detail"]["unknown"] == [
            "does_not_exist"
        ]
        response = await client.post(
            f"/api/admin/legal/offer/{row['id']}/publish",
            json={"fingerprint": preview.json()["fingerprint"]},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        published = (await client.get("/api/legal/offer")).json()
        assert (
            published["id"] == row["id"] and published["body"] == preview.json()["document"]["body"]
        )
        assert (
            "variable_snapshot" not in published
            and "&lt;Example &amp; Operator&gt;" in published["body"]
        )
        tariff = (await client.get("/api/payments/config")).json()["tariff"]
        assert (
            await client.put(
                "/api/admin/payments/tariff",
                json={**tariff, "amount_minor": tariff["amount_minor"] + 10000},
                headers=headers,
            )
        ).status_code == 200
        assert (
            await client.put(
                "/api/admin/executor",
                json={**fields, "legal_name": "Updated Example", "revision": executor["revision"]},
                headers=headers,
            )
        ).status_code == 200
        assert (await client.get("/api/legal/offer")).json() == published
        assert (await client.get(f"/api/legal/offer/revisions/{initial['id']}")).json() == initial
        payload["effective_on"] = (today + timedelta(days=3)).isoformat()
        future = (await client.post("/api/admin/legal/offer", json=payload, headers=headers)).json()
        response = await client.post(
            f"/api/admin/legal/offer/{future['id']}/publish", headers=headers
        )
        assert response.status_code == 200, response.text
        assert (await client.get("/api/legal/offer")).json()["id"] == row["id"]
        history = (
            await client.get("/api/admin/legal/offer", params={"include_total": "true"})
        ).json()
        assert history["total"] == 4
        assert {item["id"] for item in history["items"]} == {
            initial["id"],
            row["id"],
            future["id"],
            unknown.json()["id"],
        }
        assert (await client.get("/api/admin/legal/offer")).json() == history["items"]
        second_page = await client.get(
            "/api/admin/legal/offer", params={"include_total": "true", "offset": 1, "limit": 1}
        )
        assert second_page.json() == {"items": [history["items"][1]], "total": 4}
        created = await client.post(
            "/api/admin/legal-variables",
            json={"token": "promo_discount", "value": "10 процентов скидки"},
            headers=headers,
        )
        assert created.status_code == 201, created.text
        listing = (await client.get("/api/admin/legal-variables")).json()
        promo = next(item for item in listing if item["id"] == "promo_discount")
        assert promo["custom"] and promo["value"] == "10 процентов скидки"
        duplicate = await client.post(
            "/api/admin/legal-variables",
            json={"token": "promo_discount", "value": "other"},
            headers=headers,
        )
        assert duplicate.status_code == 409
        updated = await client.put(
            "/api/admin/legal-variables/promo_discount",
            json={"value": "20 процентов скидки"},
            headers=headers,
        )
        assert updated.status_code == 200, updated.text
        promo_payload = {**payload, "body": "<p>[[promo_discount]]</p>"}
        promo_preview = await client.post(
            "/api/admin/legal/offer/preview", json=promo_payload, headers=headers
        )
        assert promo_preview.status_code == 200
        assert "20 процентов скидки" in promo_preview.json()["document"]["body"]
        refreshed = await client.post("/api/admin/legal/refresh-all", headers=headers)
        assert refreshed.status_code == 200, refreshed.text
        items = refreshed.json()["items"]
        assert [item["slug"] for item in items] == ["offer", "privacy", "consent", "cookies"]
        offer_item = next(item for item in items if item["slug"] == "offer")
        assert offer_item["status"] == "published" and offer_item["uses_tariff"]
        fresh = (await client.get("/api/legal/offer")).json()
        assert fresh["id"] != row["id"] and fresh["effective_on"] == today.isoformat()
        assert (
            await client.delete("/api/admin/legal-variables/promo_discount", headers=headers)
        ).status_code == 204
        dropped = (
            await client.post("/api/admin/legal/offer", json=promo_payload, headers=headers)
        ).json()
        deleted_token = await client.post(
            f"/api/admin/legal/offer/{dropped['id']}/publish", headers=headers
        )
        assert deleted_token.status_code == 422 and deleted_token.json()["detail"]["unknown"] == [
            "promo_discount"
        ]
    async with sessions() as db:
        count = await db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.action.in_(["legal.draft", "legal.publish"]))
        )
        assert count == 6
    assert (
        sanitize_html(
            '<p onclick="alert(1)">A</p><svg><a href="javascript:alert(1)">X</a></svg><a href="java&#x09;script:alert(1)">B</a>'
        )
        == "<p>A</p><a>B</a>"
    )
    await engine.dispose()
    print(
        "R7_SMOKE_PASS: four seeds, admin authorization, CSRF, sanitization, draft, publish, schedule, history, audit"
    )


if __name__ == "__main__":
    asyncio.run(main())
