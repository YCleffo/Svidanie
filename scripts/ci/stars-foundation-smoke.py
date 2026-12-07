"""Verify XTR configuration on a disposable database without Telegram requests."""

import asyncio
from uuid import uuid4

import httpx
from aiogram.types import LabeledPrice

from app.auth.bootstrap import create
from app.config import settings
from app.db import engine
from app.main import app
from app.payments.models import PaymentOrder
from app.payments.stars_models import StarsPayment
from app.payments.stars_provider import create_invoice, invoice_payload, matches_payment


class FakeBot:
    async def create_invoice_link(
        self,
        *,
        title: str,
        description: str,
        payload: str,
        currency: str,
        prices: list[LabeledPrice],
        provider_token: str,
    ) -> str:
        assert title == "Publication"
        assert description == "Publication"
        assert payload.startswith("loventra:xtr:")
        assert currency == "XTR"
        assert provider_token == ""
        assert len(prices) == 1 and prices[0].amount == 120
        return "https://t.me/$synthetic-invoice"


async def main() -> None:
    assert settings.postgres_db.startswith("lovrenta_r10_test_")
    await create("stars-smoke-admin", "test-only-stars-password")
    headers = {"Origin": "http://test"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        public = await client.get("/api/payments/stars/config")
        assert public.status_code == 200, public.text
        config = public.json()
        assert config["currency"] == "XTR" and config["available"] is False
        assert {item["product"] for item in config["tariffs"]} == {
            "publication",
            "edit",
            "extend30",
            "extend90",
            "extend365",
            "premium",
        }
        assert all(not item["enabled"] for item in config["tariffs"])
        path = "/api/admin/payments/stars/tariffs"
        assert (await client.get(path)).status_code == 401
        assert (
            await client.post(
                "/api/auth/login",
                json={"login": "stars-smoke-admin", "password": "test-only-stars-password"},
                headers=headers,
            )
        ).status_code == 200
        rows = (await client.get(path)).json()
        row = next(item for item in rows if item["product"] == "publication")
        payload = {
            "label": "Publication",
            "amount_xtr": 120,
            "enabled": True,
            "revision": row["revision"],
        }
        assert (await client.put(path + "/publication", json=payload)).status_code == 403
        changed = await client.put(path + "/publication", json=payload, headers=headers)
        assert changed.status_code == 200, changed.text
        assert changed.json()["amount_xtr"] == 120
        assert (
            await client.put(path + "/publication", json=payload, headers=headers)
        ).status_code == 409
        assert (await client.get("/api/payments/stars/config")).json()["available"] is False
        rub = await client.get("/api/payments/config")
        assert rub.status_code == 200 and rub.json()["tariff"]["amount_minor"] == 40000
    order = PaymentOrder(
        id=uuid4(), mode="telegram_stars", amount_minor=120, label="Publication", status="creating"
    )
    payment = StarsPayment(
        order_id=order.id, telegram_user_id=123, invoice_payload=invoice_payload(order.id)
    )
    assert await create_invoice(FakeBot(), order, payment) == "https://t.me/$synthetic-invoice"
    assert not matches_payment(
        order,
        payment,
        user_id=124,
        payload=payment.invoice_payload,
        currency="XTR",
        total_amount=120,
    )
    assert not matches_payment(
        order,
        payment,
        user_id=123,
        payload=payment.invoice_payload,
        currency="RUB",
        total_amount=120,
    )
    await engine.dispose()
    print(
        "R10_FOUNDATION_PASS: isolated migration, tariffs, admin ACL, CSRF, revision, XTR invoice, disabled checkout, unchanged RUB"
    )


if __name__ == "__main__":
    asyncio.run(main())
