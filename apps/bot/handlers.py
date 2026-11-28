import os
import re

from aiogram import Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

from app.identity.security import TelegramIdentity
from app.identity.service import approve, cancel

router = Router()


@router.message(CommandStart())
async def start(message: Message, command: CommandObject) -> None:
    if (
        message.chat.type != "private"
        or os.getenv("TELEGRAM_AUTH_ENABLED", "false").lower() != "true"
    ):
        return
    code = command.args or ""
    if re.fullmatch(r"login_[A-Za-z0-9_-]{43}", code):
        await message.answer(
            "Подтвердите вход только если сами открыли сайт и запросили вход. Откажитесь от чужих запросов.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="Подтвердить вход", callback_data=code)],
                    [InlineKeyboardButton(text="Отмена", callback_data="cancel_" + code[6:])],
                ]
            ),
        )
        return
    url = os.getenv("TELEGRAM_WEBAPP_URL", "")
    if url.startswith("https://"):
        await message.answer(
            "Откройте личный кабинет.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="Открыть приложение", web_app=WebAppInfo(url=url))]
                ]
            ),
        )
    else:
        await message.answer("Приложение пока не настроено.")


@router.callback_query()
async def confirm(query: CallbackQuery) -> None:
    code = query.data or ""
    if not re.fullmatch(r"(login|cancel)_[A-Za-z0-9_-]{43}", code):
        await query.answer()
        return
    if (
        query.message is None
        or query.message.chat.type != "private"
        or query.message.chat.id != query.from_user.id
    ):
        await query.answer("Недоступно.", show_alert=True)
        return
    if os.getenv("TELEGRAM_AUTH_ENABLED", "false").lower() != "true":
        await query.answer()
        return
    if code.startswith("cancel_"):
        await cancel(code[7:])
        await query.answer("Запрос отменён.")
        return
    user = query.from_user
    success = await approve(
        code[6:], TelegramIdentity(id=user.id, first_name=user.first_name, username=user.username)
    )
    await query.answer(
        "Вход подтверждён. Вернитесь на сайт." if success else "Запрос истёк или уже использован.",
        show_alert=True,
    )
