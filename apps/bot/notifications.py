import asyncio
import logging
from datetime import UTC, datetime, timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import LinkPreviewOptions
from sqlalchemy import select

from app.auth.router import sessions
from app.catalog.contracts import Choice
from app.core.worker_health import pulse
from app.identity.models import Creator
from app.invitations.contracts import RecipientReply
from app.invitations.models import Invitation

logger = logging.getLogger(__name__)

FIELD_LABELS: dict[Choice, str] = {
    "date": "Дата",
    "time": "Время",
    "place": "Место",
    "food": "Еда",
    "drinks": "Напитки",
    "activity": "Занятие",
}


def reply_message(reply: RecipientReply) -> str:
    if reply.decision == "declined":
        return "Получатель отклонил приглашение."
    if reply.decision == "accepted":
        lines = ["Получатель принял приглашение."]
        for field, label in FIELD_LABELS.items():
            if value := reply.answers.get(field):
                lines.append(f"{label}: {value}")
        if reply.location and "place" not in reply.answers:
            lines.append("Точка встречи — в личном кабинете.")
    elif reply.gift:
        lines = ["Получен ответ на вашу открытку."]
        if reply.gift.choice:
            lines.append(f"Идея для подарка: {reply.gift.choice}")
        if reply.gift.note:
            lines.append(f"Пожелание: {reply.gift.note}")
    else:
        return "Получатель прочитал ваше поздравление."
    return "\n".join(lines)


async def notify_one(bot: Bot) -> None:
    async with sessions() as db, db.begin():
        row = await db.scalar(
            select(Invitation)
            .where(
                Invitation.responded_at.is_not(None),
                Invitation.notified_at.is_(None),
                Invitation.notify_attempts < 5,
                Invitation.notify_after <= datetime.now(UTC),
            )
            .order_by(Invitation.notify_after)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if row is None:
            return
        creator = await db.get(Creator, row.creator_id)
        if not creator or creator.telegram_id is None or not creator.telegram_notifications:
            row.notify_attempts = 5
            return
        row.notify_attempts += 1
        retry_at = datetime.now(UTC) + timedelta(minutes=2**row.notify_attempts)
        row.notify_after = retry_at
        try:
            text = (
                reply_message(RecipientReply.model_validate(row.response))
                if row.response
                else "Получен ответ на вашу открытку. Откройте личный кабинет."
            )
            if row.meeting_agreement is not None:
                text = "Получатель предложил детали встречи. Подтвердите их или предложите изменения в личном кабинете."
            await asyncio.wait_for(
                bot.send_message(
                    creator.telegram_id,
                    text,
                    link_preview_options=LinkPreviewOptions(is_disabled=True),
                ),
                timeout=15,
            )
        except TelegramRetryAfter as exc:
            row.notify_after = max(retry_at, datetime.now(UTC) + timedelta(seconds=exc.retry_after))
            logger.warning("Invitation notification rate limited; retry scheduled")
        except TelegramForbiddenError:
            row.notify_attempts = 5
            logger.warning("Invitation notification forbidden; stopped")
        except Exception:
            logger.warning("Invitation notification failed; retry scheduled")
        else:
            row.notified_at = datetime.now(UTC)


async def notification_loop(bot: Bot) -> None:
    while True:
        try:
            await notify_one(bot)
            pulse("notifications")
        except Exception:
            logger.warning("Notification worker temporarily unavailable")
        await asyncio.sleep(5)
