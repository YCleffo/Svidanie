from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.payments.models import PaymentOrder
from app.payments.stars_models import StarsPayment
from app.payments.stars_provider import invoice_payload, matches_payment
from app.payments.stars_router import StarsPriceInput


def test_stars_receipt_requires_exact_order_user_amount_and_currency() -> None:
    order = PaymentOrder(id=uuid4(), mode="telegram_stars", amount_minor=120)
    payment = StarsPayment(
        order_id=order.id, telegram_user_id=123, invoice_payload=invoice_payload(order.id)
    )
    assert matches_payment(
        order,
        payment,
        user_id=123,
        payload=payment.invoice_payload,
        currency="XTR",
        total_amount=120,
    )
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
    assert not matches_payment(
        order,
        payment,
        user_id=123,
        payload=payment.invoice_payload,
        currency="XTR",
        total_amount=119,
    )
    assert not matches_payment(
        order,
        payment,
        user_id=123,
        payload=invoice_payload(uuid4()),
        currency="XTR",
        total_amount=120,
    )
    order.mode = "yookassa_live"
    assert not matches_payment(
        order,
        payment,
        user_id=123,
        payload=payment.invoice_payload,
        currency="XTR",
        total_amount=120,
    )


@pytest.mark.parametrize("value", [0, -1, 1.5, "100", True, 10001])
def test_stars_prices_require_integer_units(value: object) -> None:
    with pytest.raises(ValidationError):
        StarsPriceInput.model_validate(
            {"label": "Publication", "amount_xtr": value, "enabled": False, "revision": 1}
        )
