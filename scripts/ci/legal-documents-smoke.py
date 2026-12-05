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
        assert (await client.get("/api/admin/legal/offer")).status_code == 401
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
            "body": '<h2>Safe content</h2><script>alert(1)</script><a href="javascript:alert(1)">Link</a>',
            "effective_on": today.isoformat(),
        }
        assert (await client.post("/api/admin/legal/offer", json=payload)).status_code == 403
        draft = await client.post("/api/admin/legal/offer", json=payload, headers=headers)
        assert draft.status_code == 201, draft.text
        row = draft.json()
        assert row["published_at"] is None
        assert row["body"] == "<h2>Safe content</h2><a>Link</a>"
        assert (await client.get("/api/legal/offer")).json()["id"] == initial["id"]
        response = await client.post(
            f"/api/admin/legal/privacy/{row['id']}/publish", headers=headers
        )
        assert response.status_code == 404
        response = await client.post(f"/api/admin/legal/offer/{row['id']}/publish", headers=headers)
        assert response.status_code == 200, response.text
        assert (await client.get("/api/legal/offer")).json()["id"] == row["id"]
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
        assert history["total"] == 3
        assert {item["id"] for item in history["items"]} == {initial["id"], row["id"], future["id"]}
        assert (await client.get("/api/admin/legal/offer")).json() == history["items"]
        second_page = await client.get(
            "/api/admin/legal/offer", params={"include_total": "true", "offset": 1, "limit": 1}
        )
        assert second_page.json() == {"items": [history["items"][1]], "total": 3}
    async with sessions() as db:
        count = await db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.action.in_(["legal.draft", "legal.publish"]))
        )
        assert count == 4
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
