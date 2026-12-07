"""Discount rounding, currency boundaries and server-owned price contracts."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.payments.contracts import Checkout
from app.payments.promos import PromotionInput, discounted_amount, scope_for


def test_discount_rounding_and_minimum() -> None:
    assert discounted_amount(40000, 25, "RUB") == 30000
    assert discounted_amount(101, 90, "RUB") == 100
    assert discounted_amount(100, 50, "RUB") == 100
    assert discounted_amount(201, 25, "XTR") == 151
    assert discounted_amount(2, 90, "XTR") == 1
    assert discounted_amount(1, 90, "XTR") == 1
    assert scope_for("yookassa_live", True) == "live"
    assert scope_for("telegram_stars", True) == "live"
    assert scope_for("telegram_stars", False) == "test"
    assert scope_for("mock", True) == "test"


def test_checkout_contract() -> None:
    payload = {"invitation_id": uuid4(), "revision": 1, "tariff_revision": 1}
    assert Checkout.model_validate({**payload, "promo_code": " sale-25 "}).promo_code == "SALE-25"
    for extra in (
        {"promo_code": "a"},
        {"promo_code": "sale", "product": "edit"},
        {"expected_amount_minor": 100},
        {"promo_code": "sale", "expected_amount_minor": 0},
        {"promo_code": "sale", "amount_minor": 100},
    ):
        with pytest.raises(ValidationError):
            Checkout.model_validate({**payload, **extra})


def test_promotion_admin_contract() -> None:
    raw = {"percent": 10, "max_uses": 100, "scope": "test", "revision": 0}
    assert PromotionInput.model_validate(raw).enabled
    for extra in (
        {"percent": 100},
        {"max_uses": 0},
        {"scope": "any"},
        {"expires_at": "2027-01-01T10:00:00"},
    ):
        with pytest.raises(ValidationError):
            PromotionInput.model_validate({**raw, **extra})
