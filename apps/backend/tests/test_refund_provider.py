import json
from uuid import uuid4

import httpx
import pytest

from app.config import settings
from app.payments.provider import ProviderUnavailable
from app.payments.refund_provider import create_test_refund, fetch_refund, matches_refund
from tests.helpers import make_payment_order, patch_yookassa_client


@pytest.mark.anyio
async def test_transport_and_gates(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in {
        "payment_mode": "yookassa_test",
        "payment_test_guard": "isolated-ci-only",
        "telegram_bot_token": "synthetic-test-token",
        "payment_test_refunds_enabled": True,
        "yookassa_shop_id": "fixture-shop",
        "yookassa_secret_key": "test_fixture",
        "payment_return_origin": "https://example.invalid",
    }.items():
        monkeypatch.setattr(settings, key, value)
    order = make_payment_order(
        mode="yookassa_test",
        shop_id="fixture-shop",
        status="succeeded",
        provider_id=uuid4(),
    )
    key, refund = uuid4(), uuid4()
    calls: list[tuple[str, str]] = []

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

    patch_yookassa_client(monkeypatch, "app.payments.refund_provider.httpx.AsyncClient", handler)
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
    assert len(calls) == 3
