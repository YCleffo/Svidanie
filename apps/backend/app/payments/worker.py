import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.auth.router import sessions
from app.payments.models import PaymentOrder
from app.payments.provider import mode
from app.payments.service import reconcile

logger = logging.getLogger(__name__)


async def payment_loop() -> None:
    while True:
        try:
            # Expired XTR invoices must release only unapproved orders.
            # Approved pre-checkouts remain reviewable for a late receipt.
            async with sessions() as db:
                expired_stars = list(
                    await db.scalars(
                        select(PaymentOrder.id)
                        .where(
                            PaymentOrder.mode == "telegram_stars",
                            PaymentOrder.status.in_(("creating", "pending")),
                            PaymentOrder.created_at < datetime.now(UTC) - timedelta(minutes=30),
                        )
                        .limit(20)
                    )
                )
            for stars_id in expired_stars:
                try:
                    await reconcile(stars_id)
                except Exception:
                    logger.warning("Expired Stars invoice reconciliation deferred")
            selected = mode()
            if selected in ("yookassa_test", "yookassa_live"):
                async with sessions() as db:
                    ids = list(
                        await db.scalars(
                            select(PaymentOrder.id)
                            .where(
                                PaymentOrder.mode == selected,
                                PaymentOrder.status.in_(("creating", "pending")),
                                PaymentOrder.updated_at < datetime.now(UTC) - timedelta(seconds=60),
                            )
                            .order_by(PaymentOrder.updated_at)
                            .limit(5)
                        )
                    )
                for order_id in ids:
                    try:
                        await reconcile(order_id)
                    except Exception:
                        logger.warning("Payment reconciliation deferred")
                        async with sessions() as db, db.begin():
                            await db.execute(
                                update(PaymentOrder)
                                .where(
                                    PaymentOrder.id == order_id,
                                    PaymentOrder.status.in_(("creating", "pending")),
                                )
                                .values(updated_at=datetime.now(UTC))
                            )
        except Exception:
            logger.warning("Payment reconciliation temporarily unavailable")
        await asyncio.sleep(30)
