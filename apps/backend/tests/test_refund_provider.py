import asyncio
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest

from app.config import settings
from app.payments.models import PaymentOrder
from app.payments.provider import ProviderUnavailable
from app.payments.refund_provider import create_test_refund, fetch_refund, matches_refund


def test_transport_and_gates(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in {
        "payment_mode": "yookassa_test",
        "payment_test_refunds_enabled": True,
        "yookassa_shop_id": "fixture-shop",
        "yookassa_secret_key": "test_fixture",
        "payment_return_origin": "https://example.invalid",
    }.items():
        monkeypatch.setattr(settings, key, value)
    now = datetime.now(UTC)
    order = PaymentOrder(
        id=uuid4(),
        invitation_id=uuid4(),
        creator_id=uuid4(),
        invitation_revision=1,
        amount_minor=40000,
        label="Test",
        mode="yookassa_test",
        shop_id="fixture-shop",
        return_url="https://example.invalid/account",
        status="succeeded",
        provider_id=uuid4(),
        created_at=now,
        updated_at=now,
    )
    key, refund = uuid4(), uuid4()
    calls: list[tuple[str, str]] = []
    real_client = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        assert request.url.host == "api.yookassa.ru"
        assert request.headers["Authorization"].startswith("Basic ")
        if request.method == "POST":
            assert request.headers["Idempotence-Key"] == str(key)
            assert json.loads(request.content) == {
                "payment_id": str(order.provider_id),
                "amount": {"value": "400.00", "currency": "RUB"},
            }
        return httpx.Response(
            200,
            json={
                "id": str(refund),
                "payment_id": str(order.provider_id),
                "status": "succeeded",
                "amount": {"value": "400.00", "currency": "RUB"},
            },
        )

    def client(
        *, auth: tuple[str, str], timeout: int, follow_redirects: bool, trust_env: bool
    ) -> httpx.AsyncClient:
        assert not follow_redirects and not trust_env
        return real_client(auth=auth, timeout=timeout, transport=httpx.MockTransport(handler))

    monkeypatch.setattr("app.payments.refund_provider.httpx.AsyncClient", client)

    async def run() -> None:
        data = await create_test_refund(order, key)
        assert data.id == refund and matches_refund(data, order, 40000)
        assert not matches_refund(data, order, 39999)
        data.amount.currency = "USD"
        assert not matches_refund(data, order, 40000)
        assert (await fetch_refund(refund)).id == refund
        with pytest.raises(ProviderUnavailable):
            await fetch_refund(uuid4())
        order.mode = "yookassa_live"
        with pytest.raises(ProviderUnavailable):
            await create_test_refund(order, key)
        order.mode = "yookassa_test"
        monkeypatch.setattr(settings, "payment_test_refunds_enabled", False)
        with pytest.raises(ProviderUnavailable):
            await create_test_refund(order, key)

    asyncio.run(run())
    assert len(calls) == 3
