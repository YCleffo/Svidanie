"""Pure validation and Bot API requests for XTR. No payment is delivered here."""

from typing import Protocol
from uuid import UUID

from aiogram.types import LabeledPrice

from app.payments.models import PaymentOrder
from app.payments.stars_models import StarsPayment

STARS_MODE = "telegram_stars"
CURRENCY = "XTR"
INVOICE_PAYLOAD_PREFIX = "loventra:xtr:"


class InvoiceBot(Protocol):
    async def create_invoice_link(
        self,
        *,
        title: str,
        description: str,
        payload: str,
        currency: str,
        prices: list[LabeledPrice],
        provider_token: str,
    ) -> str: ...


def invoice_payload(order_id: UUID) -> str:
    return INVOICE_PAYLOAD_PREFIX + order_id.hex


def matches_payment(
    order: PaymentOrder,
    payment: StarsPayment,
    *,
    user_id: int,
    payload: str,
    currency: str,
    total_amount: int,
) -> bool:
    return (
        order.mode == STARS_MODE
        and payment.order_id == order.id
        and user_id > 0
        and payment.telegram_user_id == user_id
        and payment.invoice_payload == invoice_payload(order.id)
        and payload == payment.invoice_payload
        and currency == CURRENCY
        and type(total_amount) is int
        and 1 <= total_amount <= 10000
        and total_amount == order.amount_minor
    )


async def create_invoice(bot: InvoiceBot, order: PaymentOrder, payment: StarsPayment) -> str:
    if not matches_payment(
        order,
        payment,
        user_id=payment.telegram_user_id,
        payload=payment.invoice_payload,
        currency=CURRENCY,
        total_amount=order.amount_minor,
    ):
        raise ValueError("Invalid Stars order")
    if order.status not in ("creating", "pending") or payment.paid_at is not None:
        raise ValueError("Stars order is not payable")
    return await bot.create_invoice_link(
        title=order.label[:32],
        description=order.label[:100],
        payload=payment.invoice_payload,
        currency=CURRENCY,
        prices=[LabeledPrice(label=order.label, amount=order.amount_minor)],
        provider_token="",
    )
