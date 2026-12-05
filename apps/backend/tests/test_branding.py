import httpx
import pytest
from pydantic import ValidationError

from app.branding.contracts import BrandingUpdate, PublicBranding


def test_branding_validation() -> None:
    assert PublicBranding(name="   ", primaryColor="#ABCDEF").name is None
    assert PublicBranding(primaryColor="#ABCDEF").primaryColor == "#abcdef"
    assert PublicBranding(logoUrl="https://example.com/logo.png").logoUrl is not None
    assert (
        PublicBranding(logoUrl="/brand/lovrenta.svg").logoUrl == "/brand/Lovrenta-transparent.svg"
    )
    assert (
        PublicBranding(logoUrl="/brand/Lovrenta-transparent.svg").logoUrl
        == "/brand/Lovrenta-transparent.svg"
    )
    assert (
        PublicBranding(faviconUrl="/brand/loventra.svg").faviconUrl
        == "/brand/Lovrenta-transparent.svg"
    )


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


def test_landing_video_defaults_and_customization() -> None:
    assert PublicBranding().landingVideos.meeting == "/demos/meeting.mp4"
    videos = PublicBranding.model_validate(
        {
            "landingVideos": {
                "meeting": "https://example.com/demo.webm?v=2",
                "birthday": "",
                "spring": None,
            }
        }
    ).landingVideos
    assert videos.meeting == "https://example.com/demo.webm?v=2"
    assert videos.birthday is None
    assert videos.spring is None


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/a.mp4",
        "javascript:alert(1)",
        "//example.com/a.mp4",
        "/private/a.mp4",
        "https://user:pass@example.com/a.mp4",
        "https://example.com/a.html",
    ],
)
def test_unsafe_landing_video(url: str) -> None:
    with pytest.raises(ValidationError):
        PublicBranding.model_validate({"landingVideos": {"meeting": url}})
    with pytest.raises(ValidationError):
        BrandingUpdate.model_validate(
            {"revision": 1, "hiddenLandingVideoSources": {"meeting": url}}
        )
