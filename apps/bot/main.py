import asyncio
import logging
import os
from contextlib import suppress
from typing import Protocol

from aiogram import Bot, Dispatcher

from bot.handlers import router
from bot.notifications import notification_loop

logger = logging.getLogger(__name__)


class PollingDispatcher(Protocol):
    async def start_polling(self, bot: Bot, /, *, close_bot_session: bool) -> None: ...


async def run_polling(dispatcher: PollingDispatcher, bot: Bot) -> None:
    await dispatcher.start_polling(bot, close_bot_session=False)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if os.getenv("BOT_ENABLED", "false").lower() != "true":
        logger.info("Telegram bot disabled: foundation mode; no network requests")
        await asyncio.Event().wait()
        return
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required when BOT_ENABLED=true")
    async with Bot(token=token) as bot:
        dispatcher = Dispatcher()
        dispatcher.include_router(router)
        task = asyncio.create_task(notification_loop(bot))
        try:
            await run_polling(dispatcher, bot)
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


if __name__ == "__main__":
    asyncio.run(main())
