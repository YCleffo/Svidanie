import asyncio

import httpx
import pytest
from pydantic import ValidationError

from app.admin.contracts import AdminCreate
from app.main import app


def test_login_normalization() -> None:
    assert AdminCreate(login="  TEST ", password="a-long-password").login == "test"
    with pytest.raises(ValidationError):
        AdminCreate(login="bad login", password="a-long-password")
    with pytest.raises(ValidationError):
        AdminCreate(login="test", password="short")


def test_admin_api_anonymous() -> None:
    async def check() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            for path in ("/api/admin/accounts", "/api/admin/audit", "/api/admin/overview"):
                assert (await client.get(path)).status_code == 401
            assert (
                await client.post(
                    "/api/admin/accounts",
                    json={"login": "test", "password": "a-long-password"},
                    headers={"Origin": "http://localhost:8077"},
                )
            ).status_code == 401

    asyncio.run(check())
