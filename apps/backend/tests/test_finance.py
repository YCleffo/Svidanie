import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.payments.contracts import Amount
from app.payments.finance_router import RefundRequest
from app.payments.ledger import refund_total
from app.payments.provider import mock_payment
from tests.helpers import make_payment_order


def test_refund_amount_bounds() -> None:
    row = make_payment_order(status="succeeded")
    data = mock_payment(row, "succeeded")
    assert refund_total(row, data) == 0
    for value in ("0.00", "1.23", "400.00"):
        data.refunded_amount = Amount(value=value, currency="RUB")
        assert refund_total(row, data) == round(float(value) * 100)
    for value in ("NaN", "Infinity", "-0.01", "400.01", "1.001", "invalid"):
        data.refunded_amount = Amount(value=value, currency="RUB")
        with pytest.raises(HTTPException) as exc:
            refund_total(row, data)
        assert exc.value.status_code == 409
    data.refunded_amount = Amount(value="1.00", currency="USD")
    with pytest.raises(HTTPException):
        refund_total(row, data)


def test_refund_requires_confirmation() -> None:
    assert RefundRequest(confirm=True).confirm
    for payload in ({}, {"confirm": False}, {"confirm": True, "amount": 1}):
        with pytest.raises(ValidationError):
            RefundRequest.model_validate(payload)
