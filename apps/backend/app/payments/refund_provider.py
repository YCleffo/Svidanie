"""YooKassa refund transport. Outbound creation is deliberately test-only."""

from decimal import Decimal, InvalidOperation
from typing import Literal
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.config import settings
from app.payments.contracts import Amount, ProviderModel
from app.payments.models import PaymentOrder
from app.payments.provider import ProviderUnavailable, amount_text, mode

API = "https://api.yookassa.ru/v3/refunds"


class ProviderRefund(ProviderModel):
    id: UUID
    payment_id: UUID
    status: Literal["pending", "succeeded", "canceled"]
    amount: Amount


def matches_refund(data: ProviderRefund, order: PaymentOrder, amount_minor: int) -> bool:
    try:
        amount = Decimal(data.amount.value)
        return bool(
            data.payment_id == order.provider_id
            and data.amount.currency == "RUB"
            and amount.is_finite()
            and amount == Decimal(amount_minor) / 100
        )
    except InvalidOperation:
        return False


async def fetch_refund(refund_id: UUID) -> ProviderRefund:
    if mode() not in ("yookassa_test", "yookassa_live"):
        raise ProviderUnavailable
    return await request("GET", API + "/" + str(refund_id))


async def create_test_refund(order: PaymentOrder, operation_id: UUID) -> ProviderRefund:
    if (
        not settings.payment_test_refunds_enabled
        or mode() != "yookassa_test"
        or order.mode != "yookassa_test"
        or order.shop_id != settings.yookassa_shop_id
        or order.provider_id is None
        or order.status != "succeeded"
    ):
        raise ProviderUnavailable
    return await request(
        "POST",
        API,
        {
            "payment_id": str(order.provider_id),
            "amount": {"value": amount_text(order.amount_minor), "currency": "RUB"},
        },
        operation_id,
    )


async def request(
    method: str, url: str, body: dict[str, object] | None = None, key: UUID | None = None
) -> ProviderRefund:
    try:
        async with httpx.AsyncClient(
            auth=(settings.yookassa_shop_id, settings.yookassa_secret_key),
            timeout=15,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = await client.request(
                method, url, json=body, headers={"Idempotence-Key": str(key)} if key else None
            )
            response.raise_for_status()
            result = ProviderRefund.model_validate_json(response.content)
            if method == "GET" and url.rsplit("/", 1)[-1] != str(result.id):
                raise ProviderUnavailable
            return result
    except (httpx.HTTPError, ValidationError) as exc:
        raise ProviderUnavailable from exc
