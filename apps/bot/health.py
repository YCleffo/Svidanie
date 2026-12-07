"""Observe successful long-poll responses, not just a running process."""

import logging
from time import monotonic

from aiogram import Bot
from aiogram.client.session.middlewares.base import BaseRequestMiddleware, NextRequestMiddlewareType
from aiogram.methods import GetUpdates
from aiogram.methods.base import Response, TelegramMethod, TelegramType

from app.core.installation import mark_polling_ready
from app.core.worker_health import pulse

logger = logging.getLogger(__name__)


class PollingHeartbeat(BaseRequestMiddleware):
    def __init__(self, revision: int = 0) -> None:
        self.revision = revision
        self.last_saved = 0.0

    async def __call__(
        self,
        make_request: NextRequestMiddlewareType[TelegramType],
        bot: Bot,
        method: TelegramMethod[TelegramType],
    ) -> Response[TelegramType]:
        response = await make_request(bot, method)
        if isinstance(method, GetUpdates):
            pulse("polling")
            if self.revision and monotonic() - self.last_saved >= 15:
                try:
                    await mark_polling_ready(self.revision)
                    self.last_saved = monotonic()
                except Exception:
                    logger.warning("Telegram polling state temporarily unavailable")
        return response
