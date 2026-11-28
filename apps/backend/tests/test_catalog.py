import asyncio

import httpx
import pytest
from pydantic import ValidationError

from app.catalog.contracts import TemplateContent
from app.main import app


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


def test_admin_catalog_anonymous() -> None:
    async def check() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.get("/api/admin/catalog")).status_code == 401
            assert (
                await client.get("/api/admin/catalog/templates/meeting/versions")
            ).status_code == 401
            assert (
                await client.post(
                    "/api/admin/catalog/templates/meeting/publish",
                    json={"revision": 1},
                    headers={"Origin": "https://foreign.invalid"},
                )
            ).status_code == 403

    asyncio.run(check())
