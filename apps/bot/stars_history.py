"""Recover missed invoice events from the bot's authoritative Stars history."""

import asyncio
import logging

from aiogram import Bot
from aiogram.types import StarTransaction, TransactionPartnerUser

from app.core.worker_health import pulse
from app.payments.stars_provider import CURRENCY, INVOICE_PAYLOAD_PREFIX
from app.payments.stars_receipts import store_receipt

logger = logging.getLogger(__name__)


async def recover_transaction(transaction: StarTransaction) -> bool:
    partner = transaction.source if transaction.source is not None else transaction.receiver
    if (
        not isinstance(partner, TransactionPartnerUser)
        or partner.transaction_type != "invoice_payment"
    ):
        return False
    payload = partner.invoice_payload
    if not payload or not payload.startswith(INVOICE_PAYLOAD_PREFIX):
        return False
    if transaction.nanostar_amount not in (None, 0) or transaction.amount == 0:
        logger.warning("Non-integer Stars invoice requires manual reconciliation")
        return False
    if transaction.source is not None and transaction.receiver is None and transaction.amount > 0:
        kind = "payment"
        user_id = partner.user.id
    elif transaction.receiver is not None and transaction.source is None:
        kind = "refund"
        user_id = None
    else:
        return False
    await store_receipt(
        kind=kind,
        charge_id=transaction.id,
        payload=payload,
        user_id=user_id,
        currency=CURRENCY,
        amount=abs(transaction.amount),
    )
    return True


async def recover_recent(bot: Bot, pages: int = 10) -> int:
    recovered = 0
    for page in range(pages):
        result = await bot.get_star_transactions(offset=page * 100, limit=100, request_timeout=15)
        for transaction in result.transactions:
            recovered += int(await recover_transaction(transaction))
        if len(result.transactions) < 100:
            return recovered
    logger.warning(
        "Stars history scan reached configured limit; older history requires manual reconciliation"
    )
    return recovered


async def history_loop(bot: Bot) -> None:
    while True:
        try:
            await recover_recent(bot)
            pulse("stars_history")
        except Exception:
            logger.warning("Stars history reconciliation deferred")
        await asyncio.sleep(300)
