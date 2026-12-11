import asyncio
import logging
import os
import signal
from contextlib import suppress
from typing import Protocol
from urllib.parse import urlsplit

from aiogram import Bot, Dispatcher

from app.config import Settings, settings
from app.core.installation import (
    installation_required,
    mark_polling_ready,
    public_setup_required,
    read_installation,
    telegram_config,
    telegram_context,
)
from app.core.telegram import make_bot
from app.core.worker_health import BOT, pulse, reset, set_bot_health_mode
from bot.handlers import router
from bot.health import PollingHeartbeat
from bot.menu import configure_menu
from bot.notifications import notification_loop
from bot.outbox import outbox_loop
from bot.stars import router as stars_router
from bot.stars_history import history_loop

logger = logging.getLogger(__name__)


class PollingDispatcher(Protocol):
    async def start_polling(
        self, bot: Bot, /, *, close_bot_session: bool, tasks_shutdown_timeout: float | None = None
    ) -> None: ...


async def run_polling(
    dispatcher: PollingDispatcher, bot: Bot, *, shutdown_timeout: float | None = None
) -> None:
    await dispatcher.start_polling(
        bot, close_bot_session=False, tasks_shutdown_timeout=shutdown_timeout
    )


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


def webapp_url(config: Settings) -> str:
    if config.deployment_mode == "production":
        return config.auth_origins + "/account"
    return os.getenv("TELEGRAM_WEBAPP_URL", "")


async def watch_revision(
    dispatcher: Dispatcher,
    revision: int,
    changed: asyncio.Event | None = None,
    *,
    awaiting_payments: bool = False,
) -> None:
    while True:
        await asyncio.sleep(5)
        try:
            row = await read_installation()
        except Exception:
            logger.warning("Installation state temporarily unavailable")
            continue
        if (
            row is None
            or public_setup_required(row)
            or row.telegram_revision != revision
            or installation_required(row) != awaiting_payments
        ):
            if changed is not None:
                changed.set()
            await dispatcher.stop_polling()
            return


def create_dispatcher() -> Dispatcher:
    dispatcher = Dispatcher()
    dispatcher.include_router(stars_router)
    dispatcher.include_router(router)
    return dispatcher


async def run_configured(
    config: Settings,
    revision: int = 0,
    dispatcher: Dispatcher | None = None,
    *,
    awaiting_payments: bool = False,
) -> bool:
    if not config.telegram_bot_token:
        raise RuntimeError("Telegram bot credential missing")
    validate_bot_setup(config, webapp_url(config))
    async with make_bot(config) as bot:
        bot.session.middleware.register(PollingHeartbeat(revision))
        try:
            identity = await asyncio.wait_for(bot.get_me(), timeout=15)
        except Exception:
            raise RuntimeError("Telegram bot identity check unavailable") from None
        verify_bot_username(config.telegram_bot_username, identity.username)
        try:
            webhook = await asyncio.wait_for(bot.get_webhook_info(), timeout=15)
        except Exception:
            raise RuntimeError("Telegram webhook state unavailable") from None
        if webhook.url:
            raise RuntimeError("Telegram webhook is configured; polling cannot start safely")
        await configure_menu(bot, webapp_url(config))
        dispatcher = dispatcher if dispatcher is not None else create_dispatcher()
        changed = asyncio.Event()
        tasks = [
            asyncio.create_task(notification_loop(bot)),
            asyncio.create_task(outbox_loop(bot)),
            asyncio.create_task(history_loop(bot)),
        ]
        if revision:
            tasks.append(
                asyncio.create_task(
                    watch_revision(
                        dispatcher, revision, changed, awaiting_payments=awaiting_payments
                    )
                )
            )
        try:
            await run_polling(dispatcher, bot, shutdown_timeout=20 if revision else None)
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                with suppress(asyncio.CancelledError):
                    await task
            if revision:
                with suppress(NotImplementedError):
                    loop = asyncio.get_running_loop()
                    loop.remove_signal_handler(signal.SIGTERM)
                    loop.remove_signal_handler(signal.SIGINT)
        return changed.is_set()


async def probe(config: Settings, revision: int, configure: bool) -> None:
    validate_bot_setup(config, webapp_url(config))
    async with asyncio.timeout(20), make_bot(config) as bot:
        identity = await bot.get_me()
        verify_bot_username(config.telegram_bot_username, identity.username)
        webhook = await bot.get_webhook_info()
        if webhook.url:
            raise RuntimeError("Telegram webhook prevents polling")
        if configure:
            await configure_menu(bot, webapp_url(config))
        # Verify the actual polling endpoint without acknowledging queued updates.
        await bot.get_updates(limit=1, timeout=0)
        await mark_polling_ready(revision)


async def production_loop() -> None:
    probed_revision = 0
    dispatcher = create_dispatcher()
    while True:
        try:
            row = await read_installation()
            config = telegram_config(row)
            required = public_setup_required(row)
            set_bot_health_mode("setup" if required else "active")
            if required:
                pulse("setup")
                if row is not None and config.bot_enabled:
                    await probe(
                        config, row.telegram_revision, probed_revision != row.telegram_revision
                    )
                    probed_revision = row.telegram_revision
            elif row is not None and config.bot_enabled:
                reset(BOT)
                context = telegram_context.set(config)
                try:
                    restart = await run_configured(
                        config,
                        row.telegram_revision,
                        dispatcher,
                        awaiting_payments=installation_required(row),
                    )
                    if not restart:
                        return
                finally:
                    telegram_context.reset(context)
        except Exception:
            # Never include provider exceptions: their messages may contain credentials.
            logger.warning("Telegram installation or polling temporarily unavailable")
        await asyncio.sleep(5)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    reset({**BOT, "disabled": 90, "setup": 90})
    if settings.deployment_mode == "production":
        await production_loop()
        return
    if os.getenv("BOT_ENABLED", "false").lower() != "true":
        logger.info("Telegram bot disabled: foundation mode; no network requests")
        while True:
            pulse("disabled")
            await asyncio.sleep(15)
    await run_configured(settings)


if __name__ == "__main__":
    asyncio.run(main())
