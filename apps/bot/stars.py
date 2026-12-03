# ruff: noqa: RUF001 -- Russian user-facing copy.
"""Trusted Telegram payment updates, persisted before settlement."""

import asyncio
import logging

from aiogram import F, Router
from aiogram.types import Message, PreCheckoutQuery

from app.payments.stars_receipts import store_receipt
from app.payments.stars_service import precheckout

router = Router()
logger = logging.getLogger(__name__)


@router.pre_checkout_query()
async def checkout(query: PreCheckoutQuery) -> None:
    try:
        async with asyncio.timeout(5):
            approved = await precheckout(
                query_id=query.id,
                user_id=query.from_user.id,
                payload=query.invoice_payload,
                currency=query.currency,
                amount=query.total_amount,
            )
    except Exception:
        logger.warning("Stars pre-checkout unavailable")
        approved = False
    await query.answer(
        ok=approved,
        error_message=None if approved else "Заказ недоступен. Проверьте его в Lovrenta.",
    )


async def persist(**kwargs: object) -> None:
    # Avoid acknowledging a receipt before a durable write. Provider history
    # reconciliation is still needed for a process crash before persistence.
    while True:
        try:
            await store_receipt(**kwargs)  # type: ignore[arg-type]
            return
        except ValueError:
            logger.error("Invalid Stars receipt envelope")
            raise
        except Exception:
            logger.warning("Stars receipt storage unavailable; retrying")
            await asyncio.sleep(3)


@router.message(F.successful_payment)
async def paid(message: Message) -> None:
    receipt = message.successful_payment
    if receipt is None or message.from_user is None:
        return
    await persist(
        kind="payment",
        user_id=message.from_user.id,
        payload=receipt.invoice_payload,
        currency=receipt.currency,
        amount=receipt.total_amount,
        charge_id=receipt.telegram_payment_charge_id,
    )


@router.message(F.refunded_payment)
async def refunded(message: Message) -> None:
    receipt = message.refunded_payment
    if receipt is None:
        return
    await persist(
        kind="refund",
        user_id=None,
        payload=receipt.invoice_payload,
        currency=receipt.currency,
        amount=receipt.total_amount,
        charge_id=receipt.telegram_payment_charge_id,
    )
