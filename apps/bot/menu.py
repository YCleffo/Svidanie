# ruff: noqa: RUF001 -- Russian product copy.
from urllib.parse import urlsplit, urlunsplit

from aiogram import Bot
from aiogram.types import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonWebApp,
    WebAppInfo,
)

COMMANDS = [
    BotCommand(command="start", description="Главное меню"),
    BotCommand(command="menu", description="Главное меню"),
    BotCommand(command="create", description="Создать открытку"),
    BotCommand(command="cards", description="Мои открытки"),
    BotCommand(command="referral", description="Партнёрская программа"),
    BotCommand(command="support", description="Поддержка"),
    BotCommand(command="paysupport", description="Поддержка по оплате"),
    BotCommand(command="help", description="Помощь"),
]

WELCOME = "Привет! ❤️\n\nСоздавай красивые интерактивные открытки и удивляй близких."


def app_url(base: str, path: str = "/", query: str = "") -> str | None:
    try:
        parsed = urlsplit(base)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            return None
        return urlunsplit((parsed.scheme, parsed.netloc, path, query, ""))
    except ValueError:
        return None


def app_button(text: str, url: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, web_app=WebAppInfo(url=url))


def menu_keyboard(base: str) -> InlineKeyboardMarkup | None:
    create = app_url(base, "/constructor")
    account = app_url(base, "/account")
    partners = app_url(base, "/partners")
    if not create or not account or not partners:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [app_button("💌 Создать открытку", create)],
            [app_button("🗂 Мои открытки", account)],
            [app_button("🤝 Партнёрская программа", partners)],
            [InlineKeyboardButton(text="💬 Поддержка", callback_data="menu_support")],
            [InlineKeyboardButton(text="🌐 Перейти на сайт", url=app_url(base, "/"))],
        ]
    )


async def configure_menu(bot: Bot, base: str) -> None:
    await bot.set_my_commands(COMMANDS)
    url = app_url(base, "/")
    if url:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="Открыть Lovrenta",
                web_app=WebAppInfo(url=url),
            )
        )
