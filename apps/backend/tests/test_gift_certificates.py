"""Gift codes, payment target contracts and independent publication entitlements."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.auth.security import new_token
from app.payments.contracts import Checkout
from app.payments.gifts import GiftCheckout, GiftRedeem


def test_gift_checkout_has_no_invitation_or_client_price() -> None:
    data = {"order_id": uuid4(), "tariff_revision": 1}
    assert GiftCheckout.model_validate(data).currency == "RUB"
    for extra in (
        {"amount_minor": 1},
        {"invitation_id": uuid4()},
        {"promo_code": "FREE"},
        {"currency": "USD"},
    ):
        with pytest.raises(ValidationError):
            GiftCheckout.model_validate({**data, **extra})
    with pytest.raises(ValidationError):
        Checkout.model_validate(
            {
                "product": "gift_certificate",
                "invitation_id": uuid4(),
                "revision": 1,
                "tariff_revision": 1,
            }
        )


def test_redeem_requires_a_full_length_bearer_code() -> None:
    data = {"invitation_id": uuid4(), "revision": 1}
    assert GiftRedeem.model_validate({**data, "code": new_token()}).revision == 1
    for code in ("short", "A" * 44, " " * 43, "!" * 43):
        with pytest.raises(ValidationError):
            GiftRedeem.model_validate({**data, "code": code})
