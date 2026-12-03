import httpx
import pytest
from pydantic import ValidationError

from app.branding.contracts import PublicBranding


def test_branding_validation() -> None:
    assert PublicBranding(name="   ", primaryColor="#ABCDEF").name is None
    assert PublicBranding(primaryColor="#ABCDEF").primaryColor == "#abcdef"
    assert PublicBranding(logoUrl="https://example.com/logo.png").logoUrl is not None
    assert PublicBranding(logoUrl="/brand/lovrenta.svg").logoUrl == "/brand/lovrenta.svg"
    assert PublicBranding(faviconUrl="/brand/loventra.svg").faviconUrl == "/brand/lovrenta.svg"


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "http://example.com",
        "//example.com/a",
        "/brand/other.svg",
        "/brand/lovrenta.svg?x=1",
        "/brand/../lovrenta.svg",
        "https://user:pass@example.com/a",
    ],
)
def test_unsafe_assets(url: str) -> None:
    with pytest.raises(ValidationError):
        PublicBranding(logoUrl=url)


@pytest.mark.anyio
async def test_anonymous_admin_settings(asgi_client: httpx.AsyncClient) -> None:
    assert (await asgi_client.get("/api/admin/branding")).status_code == 401
    assert (
        await asgi_client.put(
            "/api/admin/branding",
            json={"revision": 1},
            headers={"Origin": "https://other.invalid"},
        )
    ).status_code == 403


def test_telegram_support_username() -> None:
    assert PublicBranding(supportTelegram="@Lovrenta_support").supportTelegram == "Lovrenta_support"
    assert PublicBranding(supportTelegram="  ").supportTelegram is None
    assert PublicBranding().supportTelegram is None


@pytest.mark.parametrize(
    "value",
    [
        "https://t.me/username",
        "abc",
        "@@username",
        "user/name",
        "user?name",
        "user name",
        "1username",
        "a" * 33,
    ],
)
def test_invalid_telegram_support(value: str) -> None:
    with pytest.raises(ValidationError):
        PublicBranding(supportTelegram=value)
