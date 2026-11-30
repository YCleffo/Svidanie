from collections.abc import AsyncIterator

import httpx
import pytest

from app.main import app


@pytest.fixture
async def asgi_client() -> AsyncIterator[httpx.AsyncClient]:
    """Provide an in-process ASGI HTTP client for FastAPI endpoint tests."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client
