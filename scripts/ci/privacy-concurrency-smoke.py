"""ASGI concurrency regression using only newly created synthetic database fixtures."""

import asyncio
import base64
import hashlib
import hmac
import json
import time
from collections import Counter
from collections.abc import Awaitable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from uuid import UUID, uuid4

import httpx
from sqlalchemy import func, select

from app.auth.router import sessions
from app.auth.security import new_token, token_digest
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator, CreatorSession, LoginChallenge
from app.identity.router import CHALLENGE, COOKIE
from app.invitations.models import Invitation
from app.main import app
from app.media.models import MediaAsset
from app.payments.models import PaymentOrder

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII="
)
DRAFT = {
    "template_id": "meeting",
    "content": {"recipient": "Concurrency fixture", "message": "Synthetic", "theme": "rose"},
}
ORIGIN = settings.auth_origins.split(",")[0].strip()


def client(cookies: dict[str, str]) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url=ORIGIN,
        headers={"Origin": ORIGIN},
        cookies=cookies,
    )


async def fixture():
    owner = uuid4()
    telegram_id = int(owner.hex[:13], 16)
    tokens = [new_token(), new_token()]
    challenge = new_token()
    expires = datetime.now(UTC) + timedelta(minutes=5)
    async with sessions() as db, db.begin():
        db.add(Creator(id=owner, telegram_id=telegram_id, display_name="Concurrency fixture"))
        await db.flush()
        db.add_all(
            [
                CreatorSession(token_hash=token_digest(token), creator_id=owner, expires_at=expires)
                for token in tokens
            ]
        )
        db.add(
            LoginChallenge(
                code_hash=token_digest(new_token()),
                browser_hash=token_digest(challenge),
                creator_id=owner,
                expires_at=expires,
            )
        )
    return owner, telegram_id, tokens, challenge


def signed(telegram_id: int) -> str:
    fields = {
        "auth_date": str(int(time.time())),
        "query_id": uuid4().hex,
        "user": json.dumps({"id": telegram_id, "first_name": "Concurrency fixture"}),
    }
    secret = hmac.digest(b"WebAppData", settings.telegram_bot_token.encode(), "sha256")
    fields["hash"] = hmac.new(
        secret, "\n".join(f"{k}={v}" for k, v in sorted(fields.items())).encode(), hashlib.sha256
    ).hexdigest()
    return urlencode(fields)


def check(response: httpx.Response, *expected: int) -> httpx.Response:
    assert response.status_code in expected, (
        response.request.url.path,
        response.status_code,
        expected,
    )
    return response


async def remove_fixture(client: httpx.AsyncClient) -> httpx.Response:
    return await client.request("DELETE", "/api/identity/account", json={"confirm": "DELETE"})


async def gone(owner: UUID) -> None:
    async with sessions() as db:
        assert await db.get(Creator, owner) is None
        for model in (CreatorSession, LoginChallenge, Invitation, MediaAsset):
            assert (
                await db.scalar(
                    select(func.count()).select_from(model).where(model.creator_id == owner)
                )
                == 0
            ), model.__name__
        assert (
            await db.scalar(
                select(func.count())
                .select_from(PaymentOrder)
                .where(
                    PaymentOrder.creator_id == owner,
                    PaymentOrder.status.in_(("creating", "pending", "review")),
                )
            )
            == 0
        )


async def race(kind: str, lead: int, version: int) -> tuple[int, int]:
    async def stagger(operation: Awaitable[httpx.Response], delay: float) -> httpx.Response:
        if delay:
            await asyncio.sleep(delay)
        return await operation

    async def pair(
        first: Awaitable[httpx.Response], second: Awaitable[httpx.Response]
    ) -> tuple[httpx.Response, httpx.Response]:
        # Exercise simultaneous starts and bias either operation's start order.
        return await asyncio.gather(
            stagger(first, 0.015 if lead == 2 else 0),
            stagger(second, 0.015 if lead == 1 else 0),
        )

    owner, telegram_id, tokens, challenge = await fixture()
    async with (
        client({COOKIE: tokens[0]}) as first,
        client({COOKIE: tokens[1]}) as second,
        client({CHALLENGE: challenge}) as browser,
    ):
        if kind == "poll":
            a, b = await pair(remove_fixture(first), browser.post("/api/identity/poll"))
            check(a, 204)
            assert check(b, 200).json()["status"] in ("authenticated", "expired")
            check(await browser.get("/api/identity/me"), 401)
        elif kind == "login":
            a, b = await pair(
                remove_fixture(first),
                second.post("/api/identity/miniapp", json={"init_data": signed(telegram_id)}),
            )
            check(a, 204)
            check(b, 204)
            fresh = check(await second.get("/api/identity/me"), 200, 401)
            if fresh.status_code == 200:
                assert UUID(fresh.json()["id"]) != owner
                check(await remove_fixture(second), 204)
        elif kind == "upload":
            a, b = await pair(
                remove_fixture(first),
                second.post(
                    "/api/media/image",
                    content=PNG,
                    headers={"Content-Type": "application/octet-stream"},
                ),
            )
            check(a, 204)
            check(b, 201, 401)
            if b.status_code == 201:
                assert not (Path(settings.media_root) / UUID(b.json()["id"]).hex).exists()
        elif kind == "checkout":
            draft = check(
                await first.post("/api/invitations", json={**DRAFT, "template_version": version}),
                201,
            ).json()
            tariff = check(await first.get("/api/payments/config"), 200).json()["tariff"]
            a, b = await pair(
                remove_fixture(first),
                second.post(
                    "/api/payments/checkout",
                    json={
                        "invitation_id": draft["id"],
                        "revision": draft["revision"],
                        "tariff_revision": tariff["revision"],
                    },
                ),
            )
            check(a, 204, 409)
            check(b, 200, 401, 404)
            if a.status_code == 409:
                order = check(b, 200).json()
                check(
                    await second.post(
                        "/api/payments/orders/" + order["id"] + "/mock",
                        json={"outcome": "canceled"},
                    ),
                    200,
                )
                check(await remove_fixture(second), 204)
            else:
                assert b.status_code in (401, 404)
        elif kind == "draft":
            a, b = await pair(
                remove_fixture(first),
                second.post("/api/invitations", json={**DRAFT, "template_version": version}),
            )
            check(a, 204)
            check(b, 201, 401)
        elif kind == "double":
            a, b = await pair(remove_fixture(first), remove_fixture(second))
            assert sorted((a.status_code, b.status_code)) == [204, 401]
        else:
            raise AssertionError(kind)
        await gone(owner)
        return a.status_code, b.status_code


async def main():
    if (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) != (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    ):
        raise SystemExit("Isolated synthetic stack required")
    async with sessions() as db:
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
    version = template.published_version
    for kind in ("poll", "login", "upload", "checkout", "draft", "double"):
        results = Counter(
            [
                await asyncio.wait_for(race(kind, index % 3, version), timeout=20)
                for index in range(6)
            ]
        )
        print("PRIVACY_RACE_PASS", kind, dict(results), flush=True)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
