import asyncio

import httpx

from app.auth.security import DUMMY_HASH, hash_password, new_token, token_digest, verify_password
from app.main import app


def test_password_hash() -> None:
    password = "example-password-for-test"
    first = hash_password(password)
    assert first != hash_password(password)
    assert verify_password(password, first)
    assert not verify_password("wrong", first)
    assert not verify_password(password, "invalid")
    assert not verify_password(password, DUMMY_HASH)


def test_session_token() -> None:
    first = new_token()
    assert first != new_token()
    assert len(token_digest(first)) == 64
    assert first != token_digest(first)


def test_anonymous_and_cross_origin() -> None:
    async def check() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.get("/api/auth/me")).status_code == 401
            assert (
                await client.post("/api/auth/login", json={"login": "test", "password": "test"})
            ).status_code == 403
            assert (
                await client.post("/api/auth/logout", headers={"Origin": "https://other.example"})
            ).status_code == 403

    asyncio.run(check())
