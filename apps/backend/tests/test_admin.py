import httpx
import pytest
from pydantic import ValidationError

from app.admin.contracts import AdminCreate, AdminEdit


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


def test_admin_edit_validation() -> None:
    assert AdminEdit(login="  TEST ").login == "test"
    assert AdminEdit(login="test").password is None
    with pytest.raises(ValidationError):
        AdminEdit(login="bad login")
    with pytest.raises(ValidationError):
        AdminEdit(login="test", password="short")


@pytest.mark.anyio
async def test_admin_mutation_anonymous(asgi_client: httpx.AsyncClient) -> None:
    url = "/api/admin/accounts/00000000-0000-0000-0000-000000000001"
    headers = {"Origin": "http://localhost:8077"}
    assert (await asgi_client.put(url, json={"login": "test"}, headers=headers)).status_code == 401
    assert (await asgi_client.delete(url, headers=headers)).status_code == 401
