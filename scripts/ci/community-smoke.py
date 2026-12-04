"""Synthetic isolated community lifecycle; no provider calls, no real purchases."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import uuid4

import httpx
from sqlalchemy import select

from app.auth.models import Account, Session
from app.auth.router import COOKIE as ADMIN_COOKIE
from app.auth.router import sessions
from app.auth.security import new_token, token_digest
from app.config import settings
from app.db import engine
from app.engagement import Partner, Referral, Review
from app.identity.models import Creator, CreatorSession
from app.identity.router import COOKIE as OWNER_COOKIE
from app.main import app
from app.payments.models import FinanceEvent, PaymentOrder


async def main():
    if (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) != (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    ):
        raise SystemExit("Isolated synthetic stack required")
    ids = [uuid4(), uuid4()]
    admin_id, admin_token = uuid4(), new_token()
    tokens = [new_token(), new_token()]
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        for owner in ids:
            db.add(
                Creator(
                    id=owner, telegram_id=int(owner.hex[:13], 16), display_name="Community fixture"
                )
            )
        db.add(
            Account(id=admin_id, login="community-ci-" + admin_id.hex, password_hash="fixture-only")
        )
        await db.flush()
        for owner, token in zip(ids, tokens, strict=True):
            db.add(
                CreatorSession(
                    token_hash=token_digest(token),
                    creator_id=owner,
                    expires_at=now + timedelta(hours=1),
                )
            )
        db.add(
            Session(
                token_hash=token_digest(admin_token),
                account_id=admin_id,
                expires_at=now + timedelta(hours=1),
            )
        )
    origin = settings.auth_origins.split(",")[0]
    transport = httpx.ASGITransport(app=app)

    def client(cookies: dict[str, str]) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=transport, base_url=origin, headers={"Origin": origin}, cookies=cookies
        )

    def check(r: httpx.Response, status: int) -> object:
        assert r.status_code == status, (r.status_code, r.text[:300])
        return r.json() if r.content else None

    def check_object(r: httpx.Response, status: int) -> dict[str, object]:
        data = check(r, status)
        assert isinstance(data, dict), "Expected JSON object"
        return cast(dict[str, object], data)

    def check_reviews(r: httpx.Response) -> list[dict[str, object]]:
        data = check(r, 200)
        assert isinstance(data, list), "Expected reviews list"
        rows = cast(list[object], data)
        result: list[dict[str, object]] = []
        for row in rows:
            assert isinstance(row, dict), "Expected review object"
            result.append(cast(dict[str, object], row))
        return result

    def string_field(row: dict[str, object], key: str) -> str:
        value = row[key]
        assert isinstance(value, str), f"Expected string field: {key}"
        return value

    review = {
        "alias": "CI fixture",
        "body": "Synthetic review, never a real testimonial",
        "rating": 5,
        "publish_consent": True,
    }
    async with (
        client({OWNER_COOKIE: tokens[0]}) as partner,
        client({OWNER_COOKIE: tokens[1]}) as buyer,
        client({ADMIN_COOKIE: admin_token}) as admin,
        client({}) as public,
    ):
        check(await public.get("/api/community/me"), 401)
        check(await public.get("/api/admin/community"), 401)
        check(await buyer.put("/api/community/review", json=review), 403)
        check(
            await partner.post(
                "/api/community/partner",
                json={"description": "Synthetic partner application"},
                headers={"Origin": "https://invalid.example"},
            ),
            403,
        )
        applied = check_object(
            await partner.post(
                "/api/community/partner", json={"description": "Synthetic partner application"}
            ),
            200,
        )
        assert applied["code"] is None
        check(
            await partner.post(
                "/api/community/partner", json={"description": "Duplicate application"}
            ),
            409,
        )
        approved = check_object(
            await admin.patch(
                "/api/admin/community/partner/" + string_field(applied, "id"),
                json={"status": "approved"},
            ),
            200,
        )
        code = string_field(approved, "code")
        check(await partner.post("/api/community/referral", json={"code": code}), 404)
        check(await buyer.post("/api/community/referral", json={"code": code}), 204)
        check(await buyer.post("/api/community/referral", json={"code": code}), 409)
        assert check_object(await partner.get("/api/community/me"), 200)["referred"] == 1
        order_id = uuid4()
        async with sessions() as db, db.begin():
            db.add(
                PaymentOrder(
                    id=order_id,
                    invitation_id=uuid4(),
                    creator_id=ids[1],
                    invitation_revision=1,
                    amount_minor=40000,
                    label="Synthetic",
                    mode="mock",
                    shop_id="fixture",
                    return_url=origin,
                    status="succeeded",
                    created_at=datetime.now(UTC),
                    updated_at=datetime.now(UTC),
                )
            )
            await db.flush()
            db.add(
                FinanceEvent(
                    id=uuid4(),
                    order_id=order_id,
                    kind="capture",
                    mode="mock",
                    amount_minor=40000,
                    cumulative_minor=40000,
                    source="fixture",
                    created_at=datetime.now(UTC),
                )
            )
        check(await buyer.put("/api/community/review", json=review), 403)
        assert check_object(await partner.get("/api/community/me"), 200)["conversions"] == 0
        # Append a distinct synthetic live capture; never modify/delete ledger events.
        order_id = uuid4()
        async with sessions() as db, db.begin():
            db.add(
                PaymentOrder(
                    id=order_id,
                    invitation_id=uuid4(),
                    creator_id=ids[1],
                    invitation_revision=1,
                    amount_minor=40000,
                    label="Synthetic live contract fixture",
                    mode="yookassa_live",
                    shop_id="fixture",
                    return_url=origin,
                    status="succeeded",
                    created_at=datetime.now(UTC),
                    updated_at=datetime.now(UTC),
                )
            )
            await db.flush()
            db.add(
                FinanceEvent(
                    id=uuid4(),
                    order_id=order_id,
                    kind="capture",
                    mode="yookassa_live",
                    amount_minor=40000,
                    cumulative_minor=40000,
                    source="fixture",
                    created_at=datetime.now(UTC),
                )
            )
        assert check_object(await partner.get("/api/community/me"), 200)["conversions"] == 1
        check(
            await buyer.put("/api/community/review", json={**review, "publish_consent": False}), 422
        )
        submitted = check_object(await buyer.put("/api/community/review", json=review), 200)
        assert submitted["status"] == "pending"
        queue = check_object(
            await admin.get("/api/admin/community", params={"review_status": "pending"}), 200
        )
        assert any(
            r["id"] == submitted["id"] for r in cast(list[dict[str, object]], queue["reviews"])
        )
        assert cast(dict[str, int], queue["review_counts"])["pending"] >= 1
        queue = check_object(
            await admin.get("/api/admin/community", params={"review_status": "approved"}), 200
        )
        assert all(
            r["id"] != submitted["id"] for r in cast(list[dict[str, object]], queue["reviews"])
        )

        assert all(
            r["id"] != string_field(submitted, "id")
            for r in check_reviews(await public.get("/api/reviews"))
        )
        check(
            await admin.patch(
                "/api/admin/community/review/" + string_field(submitted, "id"),
                json={"status": "approved"},
            ),
            200,
        )
        assert any(
            r["id"] == string_field(submitted, "id")
            for r in check_reviews(await public.get("/api/reviews"))
        )
        check(
            await admin.patch(
                "/api/admin/community/review/" + string_field(submitted, "id"),
                json={"status": "rejected"},
            ),
            200,
        )
        assert all(
            r["id"] != submitted["id"] for r in check_reviews(await public.get("/api/reviews"))
        )
        edited = check_object(
            await buyer.put(
                "/api/community/review", json={**review, "body": "Updated synthetic review text"}
            ),
            200,
        )
        assert edited["status"] == "pending"
        assert all(
            r["id"] != submitted["id"] for r in check_reviews(await public.get("/api/reviews"))
        )
        check(
            await admin.patch(
                "/api/admin/community/review/" + string_field(submitted, "id"),
                json={"status": "approved"},
            ),
            200,
        )
        async with sessions() as db, db.begin():
            db.add(
                FinanceEvent(
                    id=uuid4(),
                    order_id=order_id,
                    kind="refund",
                    mode="yookassa_live",
                    amount_minor=40000,
                    cumulative_minor=40000,
                    source="fixture",
                    created_at=datetime.now(UTC),
                )
            )
        assert check_object(await partner.get("/api/community/me"), 200)["conversions"] == 0
        assert all(
            r["id"] != string_field(submitted, "id")
            for r in check_reviews(await public.get("/api/reviews"))
        )
        check(
            await buyer.request("DELETE", "/api/identity/account", json={"confirm": "DELETE"}), 204
        )
        assert check_object(await partner.get("/api/community/me"), 200)["referred"] == 0
    async with sessions() as db, db.begin():
        assert await db.get(Referral, ids[1]) is None
        assert await db.scalar(select(Review).where(Review.creator_id == ids[1])) is None
        # Append-only synthetic journal stays exclusively in the disposable DB.
        row = await db.get(Creator, ids[0])
        await db.delete(row)
        assert await db.scalar(select(Partner).where(Partner.creator_id == ids[0])) is None
    await engine.dispose()
    print(
        "COMMUNITY_SMOKE_PASS: review consent, paid-only, moderation, refund exclusion, referral attribution, cascade deletion"
    )


if __name__ == "__main__":
    asyncio.run(main())
