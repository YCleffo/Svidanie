from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.config import settings
from app.payments.contracts import Checkout
from app.payments.models import PaymentOrder
from app.payments.provider import payload


def order(**overrides: object) -> PaymentOrder:
    base: dict[str, object] = dict(
        id=uuid4(),
        invitation_id=None,
        creator_id=uuid4(),
        invitation_revision=0,
        product="publication",
        publication_tier="standard",
        extension_days=0,
        edit_credits=0,
        amount_minor=37600,
        label="Публикация открытки",
        mode="yookassa_live",
        shop_id="1556743",
        return_url="https://lovrenta.ru/account",
        customer_contact="payer@example.com",
        status="creating",
    )
    base.update(overrides)
    return PaymentOrder(**base)


def test_payload_includes_fiscal_receipt_for_live_mode() -> None:
    config = settings.model_copy(update={"payment_receipt_vat_code": 6})
    data = payload(order(), config)
    fiscal = data["receipt"]
    assert isinstance(fiscal, dict)
    assert fiscal["customer"] == {"email": "payer@example.com"}
    assert fiscal["items"] == [
        {
            "description": "Публикация открытки",
            "quantity": "1.00",
            "amount": {"value": "376.00", "currency": "RUB"},
            "vat_code": 6,
            "payment_mode": "full_prepayment",
            "payment_subject": "service",
        }
    ]


def test_receipt_uses_phone_when_contact_is_phone() -> None:
    config = settings.model_copy(update={"payment_receipt_vat_code": 10})
    data = payload(order(customer_contact="+7 900 000-00-00"), config)
    fiscal = data["receipt"]
    assert isinstance(fiscal, dict)
    assert fiscal["customer"] == {"phone": "+7 900 000-00-00"}
    assert fiscal["items"] == [
        {
            "description": "Публикация открытки",
            "quantity": "1.00",
            "amount": {"value": "376.00", "currency": "RUB"},
            "vat_code": 10,
            "payment_mode": "full_prepayment",
            "payment_subject": "service",
        }
    ]


@pytest.mark.parametrize("mode", ["mock", "yookassa_test", "telegram_stars"])
def test_receipt_absent_outside_live_mode(mode: str) -> None:
    data = payload(order(mode=mode, customer_contact=None))
    assert "receipt" not in data


def test_receipt_absent_without_contact() -> None:
    data = payload(order(customer_contact=None))
    assert "receipt" not in data


@pytest.mark.parametrize(
    "contact",
    ["payer@example.com", None, "  payer@example.com  "],
)
def test_checkout_accepts_valid_contact(contact: str | None) -> None:
    value = Checkout(
        invitation_id=uuid4(),
        revision=1,
        tariff_revision=1,
        customer_contact=contact,
    )
    assert value.customer_contact == (contact.strip() if contact else None)


@pytest.mark.parametrize("contact", ["bad@", "bad email", "+123", "a@b", "+7 900 000-00-00"])
def test_checkout_rejects_invalid_contact(contact: str) -> None:
    with pytest.raises(ValidationError):
        Checkout(
            invitation_id=uuid4(),
            revision=1,
            tariff_revision=1,
            customer_contact=contact,
        )
