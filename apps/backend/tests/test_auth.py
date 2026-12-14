import httpx
import pytest

from app.auth.security import DUMMY_HASH, hash_password, new_token, token_digest, verify_password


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


@pytest.mark.anyio
async def test_anonymous_and_cross_origin(asgi_client: httpx.AsyncClient) -> None:
    assert (await asgi_client.get("/api/auth/me")).status_code == 401
    session = await asgi_client.get("/api/auth/session")
    assert session.status_code == 200 and session.json() is None
    assert session.headers["Cache-Control"] == "no-store"
    assert (
        await asgi_client.post("/api/auth/login", json={"login": "test", "password": "test"})
    ).status_code == 403
    assert (
        await asgi_client.post("/api/auth/logout", headers={"Origin": "https://other.example"})
    ).status_code == 403
