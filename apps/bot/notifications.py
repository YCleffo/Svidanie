import asyncio
import logging
from datetime import UTC, datetime, timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from sqlalchemy import select

from app.auth.router import sessions
from app.identity.models import Creator
from app.invitations.models import Invitation

logger = logging.getLogger(__name__)


async def notification_loop(bot: Bot) -> None:
    while True:
        try:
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
                if row is not None:
                    creator = await db.get(Creator, row.creator_id)
                    if not creator or not creator.telegram_notifications:
                        row.notify_attempts = 5
                    else:
                        row.notify_attempts += 1
                        retry_at = datetime.now(UTC) + timedelta(minutes=2**row.notify_attempts)
                        row.notify_after = retry_at
                        try:
                            await asyncio.wait_for(
                                bot.send_message(
                                    creator.telegram_id,
                                    "Получен ответ на ваше приглашение. Откройте личный кабинет.",
                                ),
                                timeout=15,
                            )
                        except TelegramRetryAfter as exc:
                            row.notify_after = max(
                                retry_at,
                                datetime.now(UTC) + timedelta(seconds=exc.retry_after),
                            )
                            logger.warning("Invitation notification rate limited; retry scheduled")
                        except TelegramForbiddenError:
                            row.notify_attempts = 5
                            logger.warning("Invitation notification forbidden; stopped")
                        except Exception:
                            logger.warning("Invitation notification failed; retry scheduled")
                        else:
                            row.notified_at = datetime.now(UTC)
        except Exception:
            logger.warning("Notification worker temporarily unavailable")
        await asyncio.sleep(5)
