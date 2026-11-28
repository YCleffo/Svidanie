import asyncio
import logging
import os

from aiogram import Bot, Dispatcher

logger = logging.getLogger(__name__)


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
        await Dispatcher().start_polling(bot, close_bot_session=False)


if __name__ == "__main__":
    asyncio.run(main())
