"""Read-only BotFather/Bot API diagnostic. Never changes Telegram settings."""

import asyncio
import json

from aiogram import Bot
from aiogram.types import MenuButtonWebApp

from app.config import settings
from app.core.installation import read_installation, telegram_config
from app.core.telegram import make_bot
from bot.main import validate_bot_setup, verify_bot_username, webapp_url
from bot.menu import COMMANDS, app_url


async def inspect(bot: Bot, base: str, username: str) -> dict[str, bool | int]:
    identity = await bot.get_me(request_timeout=10)
    verify_bot_username(username, identity.username)
    menu = await bot.get_chat_menu_button(request_timeout=10)
    commands = await bot.get_my_commands(request_timeout=10)
    webhook = await bot.get_webhook_info(request_timeout=10)
    return {
        "identity_matches": True,
        "main_mini_app": identity.has_main_web_app is True,
        "menu_matches": isinstance(menu, MenuButtonWebApp) and menu.web_app.url == app_url(base),
        "commands_match": {item.command for item in commands}
        == {item.command for item in COMMANDS},
        "polling_compatible": not bool(webhook.url),
        "pending_updates": webhook.pending_update_count,
    }


async def main() -> int:
    config = (
        telegram_config(await read_installation())
        if settings.deployment_mode == "production"
        else settings
    )
    base = webapp_url(config)
    if (
        not config.telegram_auth_enabled
        or not config.telegram_bot_token
        or config.telegram_bot_token == "synthetic-test-token"
        or not config.telegram_bot_username
        or app_url(base) is None
    ):
        print(
            json.dumps(
                {
                    "status": "blocked",
                    "reason": "Telegram identity and HTTPS URL must be configured",
                }
            )
        )
        return 2
    try:
        validate_bot_setup(config, base)
        async with make_bot(config) as bot:
            async with asyncio.timeout(45):
                result = await inspect(bot, base, config.telegram_bot_username)
    except Exception:
        print(
            json.dumps({"status": "blocked", "reason": "Telegram configuration or API unavailable"})
        )
        return 2
    passed = all(value for key, value in result.items() if key != "pending_updates")
    print(json.dumps({"status": "pass" if passed else "review", **result}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
