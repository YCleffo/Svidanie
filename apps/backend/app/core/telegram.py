"""Create Telegram clients without allowing sandbox traffic to reach the live Bot API."""

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer

from app.config import Settings, settings
from app.core.telegram_test import manual_test_environment

TEST_API = TelegramAPIServer(
    base="https://api.telegram.org/bot{token}/test/{method}",
    file="https://api.telegram.org/file/bot{token}/test/{path}",
)


def make_bot(config: Settings = settings) -> Bot:
    if not config.telegram_api_test:
        return Bot(config.telegram_bot_token)
    if not manual_test_environment(config):
        raise RuntimeError("Unsafe Telegram test API configuration")
    return Bot(config.telegram_bot_token, session=AiohttpSession(api=TEST_API))
