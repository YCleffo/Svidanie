import asyncio

import httpx
import pytest
from pydantic import ValidationError

from app.branding.contracts import PublicBranding
from app.main import app


def test_branding_validation() -> None:
    assert PublicBranding(name="   ", primaryColor="#ABCDEF").name is None
    assert PublicBranding(primaryColor="#ABCDEF").primaryColor == "#abcdef"
    assert PublicBranding(logoUrl="https://example.com/logo.png").logoUrl is not None
    assert PublicBranding(logoUrl="/brand/loventra.svg").logoUrl == "/brand/loventra.svg"


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "http://example.com",
        "//example.com/a",
        "/brand/other.svg",
        "/brand/loventra.svg?x=1",
        "/brand/../loventra.svg",
        "https://user:pass@example.com/a",
    ],
)
def test_unsafe_assets(url: str) -> None:
    with pytest.raises(ValidationError):
        PublicBranding(logoUrl=url)


def test_anonymous_admin_settings() -> None:
    async def check() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.get("/api/admin/branding")).status_code == 401
            assert (
                await client.put(
                    "/api/admin/branding",
                    json={"revision": 1},
                    headers={"Origin": "https://other.invalid"},
                )
            ).status_code == 403

    asyncio.run(check())


def test_telegram_support_username() -> None:
    assert PublicBranding(supportTelegram="@Loventra_support").supportTelegram == "Loventra_support"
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
