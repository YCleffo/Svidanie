import httpx
import pytest
from pydantic import SecretStr, ValidationError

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
    assert AdminEdit(login="  TEST ", current_password=SecretStr("fixture")).login == "test"
    with pytest.raises(ValidationError):
        AdminEdit(login="bad login", current_password=SecretStr("fixture"))
    with pytest.raises(ValidationError):
        AdminEdit.model_validate({"login": "test"})
    with pytest.raises(ValidationError):
        AdminEdit.model_validate(
            {"login": "test", "current_password": "fixture", "password": "bypass"}
        )


@pytest.mark.anyio
async def test_admin_mutation_anonymous(asgi_client: httpx.AsyncClient) -> None:
    url = "/api/admin/accounts/00000000-0000-0000-0000-000000000001"
    headers = {"Origin": "http://localhost:8077"}
    assert (
        await asgi_client.put(
            url, json={"login": "test", "current_password": "fixture"}, headers=headers
        )
    ).status_code == 401
    assert (
        await asgi_client.request(
            "DELETE", url, headers=headers, json={"current_password": "fixture"}
        )
    ).status_code == 401


@pytest.mark.anyio
async def test_reset_requires_authentication(asgi_client: httpx.AsyncClient) -> None:
    assert (
        await asgi_client.post(
            "/api/admin/accounts/00000000-0000-0000-0000-000000000001/reset-password",
            headers={"Origin": "http://localhost:8077"},
            json={"current_password": "fixture"},
        )
    ).status_code == 401
    assert (
        await asgi_client.post(
            "/api/auth/change-password",
            headers={"Origin": "http://localhost:8077"},
            json={"current_password": "fixture", "new_password": "new-fixture-password"},
        )
    ).status_code == 401


@pytest.mark.anyio
async def test_bulk_creator_logout_requires_admin(asgi_client: httpx.AsyncClient) -> None:
    response = await asgi_client.post(
        "/api/admin/creators/revoke-sessions",
        headers={"Origin": "http://localhost:8077"},
        json={"current_password": "fixture"},
    )
    assert response.status_code == 401
