"""Create the single configured Telegram Bot API client."""

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession

from app.config import Settings
from app.core.installation import telegram_settings


def make_bot(config: Settings | None = None, *, token: str | None = None) -> Bot:
    config = config if config is not None else telegram_settings()
    proxy = config.telegram_proxy_url.get_secret_value()
    session = AiohttpSession(proxy=proxy) if proxy else None
    return Bot(token if token is not None else config.telegram_bot_token, session=session)
