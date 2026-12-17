import httpx
import pytest
from pydantic import ValidationError

from app.catalog.contracts import TemplateColors, TemplateContent


def test_template_validation() -> None:
    valid = TemplateContent(
        label="Test",
        title="Hello",
        message="Message",
        themes=["rose"],
        default_theme="rose",
        mode="invitation",
    )
    assert valid.mode == "invitation"
    for changes in (
        {"fields": ["date", "date"]},
        {"mode": "unsupported"},
        {"default_theme": "sage"},
        {"themes": ["rose", "rose"]},
        {"animation": "javascript"},
    ):
        with pytest.raises(ValidationError):
            TemplateContent.model_validate({**valid.model_dump(), **changes})


def test_template_palette_validation() -> None:
    valid = TemplateContent(
        label="Test",
        title="Hello",
        message="Message",
        themes=["rose"],
        default_theme="rose",
        mode="invitation",
        colors=TemplateColors(accent="#80364a", surface="#f8e3e7", ink="#80364a"),
    )
    assert valid.colors is not None and valid.colors.accent == "#80364a"
    for colors in (
        {"accent": "#80364a", "surface": "#f8e3e7", "ink": "#f8e3e7"},
        {"accent": "#e9d2d8", "surface": "#f8e3e7", "ink": "#80364a"},
        {"accent": "rose", "surface": "#f8e3e7", "ink": "#80364a"},
        {"accent": "#80364a", "surface": "#f8e3e7"},
        {"accent": "#80364a", "surface": "#f8e3e7", "ink": "#80364a", "extra": 1},
    ):
        with pytest.raises(ValidationError):
            TemplateContent.model_validate(
                {**valid.model_dump(exclude={"colors"}), "colors": colors}
            )
    assert TemplateContent.model_validate(valid.model_dump(exclude={"colors"})).colors is None


@pytest.mark.anyio
async def test_admin_catalog_anonymous(asgi_client: httpx.AsyncClient) -> None:
    assert (await asgi_client.get("/api/admin/catalog")).status_code == 401
    assert (
        await asgi_client.get("/api/admin/catalog/templates/meeting/versions")
    ).status_code == 401
    assert (
        await asgi_client.post(
            "/api/admin/catalog/templates/meeting/publish",
            json={"revision": 1},
            headers={"Origin": "https://foreign.invalid"},
        )
    ).status_code == 403
