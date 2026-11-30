import httpx
import pytest
from pydantic import ValidationError

from app.admin.contracts import AdminCreate


def test_login_normalization() -> None:
    assert AdminCreate(login="  TEST ", password="a-long-password").login == "test"
    with pytest.raises(ValidationError):
        AdminCreate(login="bad login", password="a-long-password")
    with pytest.raises(ValidationError):
        AdminCreate(login="test", password="short")


@pytest.mark.anyio
async def test_admin_api_anonymous(asgi_client: httpx.AsyncClient) -> None:
    for path in ("/api/admin/accounts", "/api/admin/audit", "/api/admin/overview"):
        assert (await asgi_client.get(path)).status_code == 401
    assert (
        await asgi_client.post(
            "/api/admin/accounts",
            json={"login": "test", "password": "a-long-password"},
            headers={"Origin": "http://localhost:8077"},
        )
    ).status_code == 401
