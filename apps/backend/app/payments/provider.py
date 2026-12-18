import logging
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.config import Settings, settings
from app.payments.contracts import Mode, ProviderPayment
from app.payments.credentials import fixture_allowed, runtime_config
from app.payments.models import PaymentOrder

logger = logging.getLogger(__name__)

API = "https://api.yookassa.ru/v3/payments"


class ProviderUnavailable(Exception):
    pass


def describe_failure(exc: Exception) -> str:
    """Merchant-facing detail without credentials or payer data."""
    if isinstance(exc, httpx.HTTPStatusError):
        try:
            payload: dict[str, object] = exc.response.json()
        except ValueError:
            payload = {}
        parts = [str(exc.response.status_code)]
        parts.extend(
            str(payload[key]) for key in ("description", "code", "parameter") if payload.get(key)
        )
        return " ".join(parts)
    return type(exc).__name__


def configured_mode(config: Settings) -> Mode:
    value = config.payment_mode
    if value == "mock":
        return (
            "mock"
            if (
                config.deployment_mode == "local"
                and not config.telegram_stars_enabled
                and not config.telegram_stars_refunds_enabled
                and not config.payment_live_approved
                and not config.payment_fiscal_external_confirmed
            )
            else "disabled"
        )
    try:
        origin = urlsplit(config.payment_return_origin)
        _ = origin.port
    except ValueError:
        return "disabled"
    configured = bool(
        config.yookassa_shop_id
        and config.yookassa_secret_key
        and origin.scheme == "https"
        and origin.hostname
        and not origin.username
        and not origin.password
        and origin.path in ("", "/")
        and not origin.query
        and not origin.fragment
    )
    if (
        configured
        and value == "yookassa_test"
        and fixture_allowed(config)
        and config.yookassa_secret_key.startswith("test_")
    ):
        return "yookassa_test"
    if (
        configured
        and value == "yookassa_live"
        and config.deployment_mode == "production"
        and config.yookassa_secret_key.startswith("live_")
        and config.auth_cookie_secure
        and config.payment_return_origin.rstrip("/")
        in {item.strip().rstrip("/") for item in config.auth_origins.split(",")}
        and config.payment_live_approved
        and config.payment_fiscal_external_confirmed
    ):
        return "yookassa_live"
    return "disabled"


def mode() -> Mode:
    return configured_mode(settings)


async def runtime_mode() -> Mode:
    return configured_mode(await runtime_config())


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


def receipt(order: PaymentOrder, config: Settings) -> dict[str, object] | None:
    """Fiscal receipt for live YooKassa shops; payer contact is required by 54-FZ."""
    if order.mode != "yookassa_live" or not order.customer_contact:
        return None
    contact = order.customer_contact
    return {
        "customer": {"email": contact} if "@" in contact else {"phone": contact},
        "items": [
            {
                "description": order.label[:128],
                "quantity": "1.00",
                "amount": {"value": amount_text(order.amount_minor), "currency": "RUB"},
                "vat_code": config.payment_receipt_vat_code,
                "payment_mode": "full_prepayment",
                "payment_subject": "service",
            }
        ],
    }


def payload(order: PaymentOrder, config: Settings | None = None) -> dict[str, object]:
    data: dict[str, object] = {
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
    fiscal = receipt(order, config or settings)
    if fiscal is not None:
        data["receipt"] = fiscal
    return data


async def call(
    method: str,
    order: PaymentOrder,
    payment_id: UUID | None = None,
    *,
    config: Settings | None = None,
) -> ProviderPayment:
    config = config if config is not None else await runtime_config()
    if (
        method not in ("GET", "POST")
        or (method == "GET") != (payment_id is not None)
        or configured_mode(config) != order.mode
        or order.mode not in ("yookassa_test", "yookassa_live")
        or order.shop_id != config.yookassa_shop_id
    ):
        logger.warning(
            "Provider call guard rejected order mode=%s shop=%s", order.mode, order.shop_id
        )
        raise ProviderUnavailable
    try:
        async with httpx.AsyncClient(
            auth=(config.yookassa_shop_id, config.yookassa_secret_key),
            timeout=15,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = await client.request(
                method,
                API + ("/" + str(payment_id) if payment_id else ""),
                json=payload(order, config) if method == "POST" else None,
                headers={"Idempotence-Key": str(order.id)} if method == "POST" else None,
            )
            response.raise_for_status()
            result = ProviderPayment.model_validate_json(response.content)
            if payment_id is not None and result.id != payment_id:
                raise ProviderUnavailable
            return result
    except (httpx.HTTPError, ValidationError) as exc:
        detail = describe_failure(exc)
        logger.warning("YooKassa provider call failed: %s", detail)
        raise ProviderUnavailable(detail) from exc
