import asyncio
import logging
import os
from contextlib import suppress
from typing import Protocol
from urllib.parse import urlsplit

from aiogram import Bot, Dispatcher

from app.config import Settings, settings
from app.core.telegram import make_bot
from app.core.worker_health import BOT, pulse, reset
from bot.handlers import router
from bot.health import PollingHeartbeat
from bot.menu import configure_menu
from bot.notifications import notification_loop
from bot.outbox import outbox_loop
from bot.stars import router as stars_router
from bot.stars_history import history_loop

logger = logging.getLogger(__name__)


class PollingDispatcher(Protocol):
    async def start_polling(self, bot: Bot, /, *, close_bot_session: bool) -> None: ...


async def run_polling(dispatcher: PollingDispatcher, bot: Bot) -> None:
    await dispatcher.start_polling(bot, close_bot_session=False)


def validate_bot_setup(config: Settings, webapp_url: str) -> None:
    if config.deployment_mode != "production":
        return
    if not config.telegram_auth_enabled or not config.telegram_bot_username:
        raise RuntimeError("Production bot requires configured Telegram identity")
    try:
        url = urlsplit(webapp_url)
        origin = f"{url.scheme}://{url.netloc}"
        if (
            origin != config.auth_origins
            or url.scheme != "https"
            or url.query
            or url.fragment
            or url.username
            or url.password
        ):
            raise ValueError
    except ValueError:
        raise RuntimeError("Telegram WebApp URL must match canonical HTTPS origin") from None


def verify_bot_username(expected: str, actual: str | None) -> None:
    if expected and (actual or "").casefold() != expected.casefold():
        raise RuntimeError("Telegram bot username does not match configuration")


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    reset({**BOT, "disabled": 90})
    if os.getenv("BOT_ENABLED", "false").lower() != "true":
        logger.info("Telegram bot disabled: foundation mode; no network requests")
        while True:
            pulse("disabled")
            await asyncio.sleep(15)
    token = settings.telegram_bot_token
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required when BOT_ENABLED=true")
    validate_bot_setup(settings, os.getenv("TELEGRAM_WEBAPP_URL", ""))
    async with make_bot() as bot:
        bot.session.middleware.register(PollingHeartbeat())
        try:
            identity = await asyncio.wait_for(bot.get_me(), timeout=15)
        except Exception:
            raise RuntimeError("Telegram bot identity check unavailable") from None
        verify_bot_username(settings.telegram_bot_username, identity.username)
        try:
            webhook = await asyncio.wait_for(bot.get_webhook_info(), timeout=15)
        except Exception:
            raise RuntimeError("Telegram webhook state unavailable") from None
        if webhook.url:
            raise RuntimeError("Telegram webhook is configured; polling cannot start safely")
        await configure_menu(bot, os.getenv("TELEGRAM_WEBAPP_URL", ""))
        dispatcher = Dispatcher()
        dispatcher.include_router(stars_router)
        dispatcher.include_router(router)
        tasks = [
            asyncio.create_task(notification_loop(bot)),
            asyncio.create_task(outbox_loop(bot)),
            asyncio.create_task(history_loop(bot)),
        ]
        try:
            await run_polling(dispatcher, bot)
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                with suppress(asyncio.CancelledError):
                    await task


if __name__ == "__main__":
    asyncio.run(main())
