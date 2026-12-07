import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.auth.router import sessions
from app.core.worker_health import pulse
from app.payments.models import FinanceEvent, PaymentOrder, RefundOperation
from app.payments.provider import runtime_mode
from app.payments.refund_service import advance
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
                        .order_by(PaymentOrder.updated_at, PaymentOrder.id)
                        .limit(20)
                    )
                )
            for stars_id in expired_stars:
                try:
                    await reconcile(stars_id)
                except Exception:
                    logger.warning("Expired Stars invoice reconciliation deferred")
            selected = await runtime_mode()
            if selected in ("yookassa_test", "yookassa_live"):
                async with sessions() as db:
                    ids = list(
                        await db.scalars(
                            select(PaymentOrder.id)
                            .where(
                                PaymentOrder.mode == selected,
                                (PaymentOrder.status.in_(("creating", "pending")))
                                | (
                                    (PaymentOrder.status == "review")
                                    & PaymentOrder.provider_id.is_not(None)
                                    & ~select(FinanceEvent.id)
                                    .where(
                                        FinanceEvent.order_id == PaymentOrder.id,
                                        FinanceEvent.kind == "capture",
                                    )
                                    .exists()
                                ),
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
                                    PaymentOrder.status.in_(("creating", "pending", "review")),
                                )
                                .values(updated_at=datetime.now(UTC))
                            )
            if selected == "yookassa_test":
                async with sessions() as db:
                    refund_ids = list(
                        await db.scalars(
                            select(RefundOperation.order_id)
                            .join(PaymentOrder, PaymentOrder.id == RefundOperation.order_id)
                            .where(
                                RefundOperation.status == "pending",
                                RefundOperation.provider_id.is_not(None),
                                PaymentOrder.mode == selected,
                            )
                            .order_by(RefundOperation.created_at)
                            .limit(5)
                        )
                    )
                for order_id in refund_ids:
                    try:
                        await advance(order_id, None)
                    except Exception:
                        logger.warning("Existing test refund reconciliation deferred")
            pulse("payments")
        except Exception:
            logger.warning("Payment reconciliation temporarily unavailable")
        await asyncio.sleep(30)
