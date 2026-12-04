from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.config import settings
from app.core.telegram_test import manual_test_payments
from app.payments.contracts import Mode, ProviderPayment
from app.payments.models import PaymentOrder

API = "https://api.yookassa.ru/v3/payments"


class ProviderUnavailable(Exception):
    pass


def mode() -> Mode:
    value = settings.payment_mode
    if (
        value == "mock"
        and settings.deployment_mode == "local"
        and settings.payment_test_guard == "isolated-ci-only"
        and settings.telegram_bot_token == "synthetic-test-token"
    ):
        return "mock"
    if manual_test_payments(settings):
        return "mock"
    try:
        origin = urlsplit(settings.payment_return_origin)
    except ValueError:
        return "disabled"
    configured = bool(
        settings.yookassa_shop_id
        and settings.yookassa_secret_key
        and origin.scheme == "https"
        and origin.hostname
        and not origin.username
        and not origin.password
        and origin.path in ("", "/")
        and not origin.query
        and not origin.fragment
    )
    if configured and value == "yookassa_test" and settings.yookassa_secret_key.startswith("test_"):
        return "yookassa_test"
    if (
        configured
        and value == "yookassa_live"
        and settings.yookassa_secret_key.startswith("live_")
        and settings.auth_cookie_secure
        and settings.payment_return_origin.rstrip("/")
        in {item.strip().rstrip("/") for item in settings.auth_origins.split(",")}
        and settings.payment_live_approved
        and settings.payment_fiscal_external_confirmed
    ):
        return "yookassa_live"
    return "disabled"


def amount_text(minor: int) -> str:
    return f"{minor // 100}.{minor % 100:02d}"


def matches(order: PaymentOrder, data: ProviderPayment) -> bool:
    try:
        amount = Decimal(data.amount.value)
        if not amount.is_finite():
            return False
        expected = Decimal(order.amount_minor) / 100
        return bool(
            data.amount.currency == "RUB"
            and amount == expected
            and data.metadata.get("order_id") == str(order.id)
            and data.test == (order.mode != "yookassa_live")
            and data.recipient.account_id == order.shop_id
            and (order.provider_id is None or order.provider_id == data.id)
        )
    except InvalidOperation:
        return False


def mock_payment(order: PaymentOrder, status: str) -> ProviderPayment:
    return ProviderPayment.model_validate(
        {
            "id": str(order.id),
            "status": status,
            "paid": status == "succeeded",
            "test": True,
            "amount": {"value": amount_text(order.amount_minor), "currency": "RUB"},
            "metadata": {"order_id": str(order.id)},
            "recipient": {"account_id": "mock"},
        }
    )


def payload(order: PaymentOrder) -> dict[str, object]:
    return {
        "amount": {"value": amount_text(order.amount_minor), "currency": "RUB"},
        "capture": True,
        "payment_method_data": {"type": "sbp" if order.mode == "yookassa_live" else "bank_card"},
        "confirmation": {
            "type": "redirect",
            "return_url": order.return_url,
        },
        "description": order.label,
        "metadata": {"order_id": str(order.id)},
    }


async def call(method: str, order: PaymentOrder, payment_id: UUID | None = None) -> ProviderPayment:
    if (
        method not in ("GET", "POST")
        or (method == "GET") != (payment_id is not None)
        or mode() != order.mode
        or order.mode not in ("yookassa_test", "yookassa_live")
        or order.shop_id != settings.yookassa_shop_id
    ):
        raise ProviderUnavailable
    try:
        async with httpx.AsyncClient(
            auth=(settings.yookassa_shop_id, settings.yookassa_secret_key),
            timeout=15,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = await client.request(
                method,
                API + ("/" + str(payment_id) if payment_id else ""),
                json=payload(order) if method == "POST" else None,
                headers={"Idempotence-Key": str(order.id)} if method == "POST" else None,
            )
            response.raise_for_status()
            result = ProviderPayment.model_validate_json(response.content)
            if payment_id is not None and result.id != payment_id:
                raise ProviderUnavailable
            return result
    except (httpx.HTTPError, ValidationError) as exc:
        raise ProviderUnavailable from exc
