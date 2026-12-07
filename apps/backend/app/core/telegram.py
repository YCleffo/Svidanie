"""Create the single configured Telegram Bot API client."""

from aiogram import Bot

from app.config import Settings
from app.core.installation import telegram_settings


def make_bot(config: Settings | None = None) -> Bot:
    config = config if config is not None else telegram_settings()
    return Bot(config.telegram_bot_token)
