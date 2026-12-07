import asyncio
import logging
from datetime import UTC, datetime, timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from sqlalchemy import select

from app.auth.router import sessions
from app.core.worker_health import pulse
from app.identity.models import Creator
from app.identity.telegram_notifications import TelegramNotification
from app.invitations.delivery import deliver_scheduled
from app.invitations.models import Invitation
from app.invitations.reminders import deliver_reminder

logger = logging.getLogger(__name__)

MESSAGES = {
    "meeting_proposal": "Получено новое предложение встречи. Проверьте согласование в личном кабинете.",
    "meeting_confirmed": "Получатель подтвердил детали встречи.",
    "meeting_cancelled": "Получатель отменил согласование встречи.",
    "stars_refund": "Возврат Telegram Stars подтверждён. Проверьте историю платежей в Lovrenta.",
    "published": "💌 Оплата подтверждена. Ваша открытка опубликована!",
    "opened": "💌 Вашу открытку открыли.",
    "extended": "✅ Оплата подтверждена. Срок действия открытки продлён.",
    "edit": "✅ Оплата подтверждена. Доступна дополнительная правка.",
    "expiring": "⏳ Срок действия вашей открытки истекает менее чем через сутки.",
    "expired": "Срок действия вашей открытки истёк.",
    "support_reply": "💬 Получен ответ поддержки. Откройте обращение.",
}


async def deliver_one(bot: Bot) -> None:
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        row = await db.scalar(
            select(TelegramNotification)
            .where(
                TelegramNotification.completed_at.is_(None),
                TelegramNotification.available_at <= now,
            )
            .order_by(TelegramNotification.available_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if row is None:
            return
        creator = await db.get(Creator, row.creator_id)
        invitation = await db.get(Invitation, row.invitation_id) if row.invitation_id else None
        text = MESSAGES.get(row.kind)
        if (
            not creator
            or not creator.telegram_notifications
            or not text
            or (row.invitation_id and (not invitation or invitation.status != "published"))
            or (
                row.expected_expiry is not None
                and (invitation is None or invitation.expires_at != row.expected_expiry)
            )
            or (
                row.kind == "expiring"
                and row.expected_expiry is not None
                and row.expected_expiry <= now
            )
        ):
            row.completed_at, row.outcome = now, "skipped"
            return
        row.attempts += 1
        row.available_at = now + timedelta(minutes=2 ** min(row.attempts, 6))
        try:
            await asyncio.wait_for(bot.send_message(creator.telegram_id, text), timeout=15)
        except TelegramRetryAfter as exc:
            row.available_at = max(row.available_at, now + timedelta(seconds=exc.retry_after))
            if row.attempts >= 5:
                row.completed_at, row.outcome = now, "failed"
        except TelegramForbiddenError:
            row.completed_at, row.outcome = now, "forbidden"
        except Exception:
            if row.attempts >= 5:
                row.completed_at, row.outcome = now, "failed"
            logger.warning("Telegram outbox delivery deferred")
        else:
            row.completed_at, row.outcome = datetime.now(UTC), "sent"


async def outbox_loop(bot: Bot) -> None:
    while True:
        try:
            await deliver_one(bot)
            await deliver_scheduled(bot)
            await deliver_reminder(bot)
            pulse("outbox")
        except Exception:
            logger.warning("Telegram outbox unavailable")
        await asyncio.sleep(3)
