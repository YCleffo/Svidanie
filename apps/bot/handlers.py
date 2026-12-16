# ruff: noqa: RUF001 -- Russian product copy.
import os
import re

from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from app.auth.router import sessions
from app.auth.telegram_link import confirm_from_bot
from app.branding.models import Branding
from app.core.installation import telegram_settings
from app.identity.security import TelegramIdentity
from app.identity.service import approve, cancel
from app.invitations.delivery import consent
from bot.menu import WELCOME, app_button, app_url, menu_keyboard

router = Router()


def available(message: Message) -> bool:
    return (
        message.chat.type == "private"
        and telegram_settings().telegram_auth_enabled
        and 0 < message.chat.id < 2**52
    )


def base_url() -> str:
    config = telegram_settings()
    if config.deployment_mode == "production":
        return config.auth_origins + "/account"
    return os.getenv("TELEGRAM_WEBAPP_URL", "")


async def show_menu(message: Message) -> None:
    keyboard = menu_keyboard(base_url())
    await message.answer(
        WELCOME if keyboard else "Приложение пока не настроено.",
        reply_markup=keyboard,
    )


async def show_support(message: Message) -> None:
    async with sessions() as db:
        branding = await db.get(Branding, 1)
        contact = branding.support_telegram if branding else None
        email = branding.contact_email if branding else None
    url = app_url(base_url(), "/support")
    if url:
        buttons = [[app_button("Открыть обращения", url)]]
        if contact and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{4,31}", contact):
            buttons.append(
                [InlineKeyboardButton(text="Связаться в Telegram", url=f"https://t.me/{contact}")]
            )
        await message.answer(
            "Создайте обращение в Lovrenta. Для вопросов об оплате укажите номер заказа, "
            "но не отправляйте пароли или платёжные данные.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        )
        return
    if contact and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{4,31}", contact):
        await message.answer(
            "Напишите в поддержку. Для вопросов об оплате укажите номер заказа, "
            "но не отправляйте пароли или платёжные данные.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="Связаться с поддержкой", url=f"https://t.me/{contact}"
                        )
                    ]
                ]
            ),
        )
    elif email:
        await message.answer(f"Поддержка: {email}. Для вопросов об оплате укажите номер заказа.")
    else:
        await message.answer("Контакты поддержки пока не настроены.")


@router.message(CommandStart())
async def start(message: Message, command: CommandObject) -> None:
    if not available(message):
        return
    code = command.args or ""
    if re.fullmatch(r"delivery_[A-Za-z0-9_-]{43}", code):
        token = code[9:]
        await message.answer(
            "Вам предлагают получить одно запланированное послание от человека, который прислал эту ссылку. Подтвердите получение только если согласны. Можно отказаться до отправки.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="Согласен получить", callback_data="dyes_" + token)]
                ]
            ),
        )
        return
    if re.fullmatch(r"adm_[A-Za-z0-9_-]{43}", code):
        await message.answer(
            "Подтвердите привязку Telegram к вашему административному профилю Lovrenta, только если сами начали её в кабинете. Это не предоставляет права администратора.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="Подтвердить привязку", callback_data=code)]
                ]
            ),
        )
        return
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
    if re.fullmatch(r"ref_[a-f0-9]{24}", code):
        url = app_url(base_url(), "/account", "ref=" + code[4:])
        if url:
            await message.answer(
                "Откройте приглашение партнёра.",
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[app_button("Принять приглашение", url)]],
                ),
            )
            return
    await show_menu(message)


@router.message(Command("menu", "help"))
async def menu(message: Message) -> None:
    if available(message):
        await show_menu(message)


@router.message(Command("create", "cards", "referral"))
async def section(message: Message, command: CommandObject) -> None:
    if not available(message):
        return
    path, title = {
        "create": ("/constructor", "Создать открытку"),
        "cards": ("/account", "Мои открытки"),
        "referral": ("/partners", "Партнёрская программа"),
    }[command.command.lower()]
    url = app_url(base_url(), path)
    if url:
        await message.answer(
            title,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[app_button(title, url)]],
            ),
        )
    else:
        await show_menu(message)


@router.message(Command("support", "paysupport"))
async def support(message: Message) -> None:
    if available(message):
        await show_support(message)


@router.callback_query()
async def confirm(query: CallbackQuery) -> None:
    code = query.data or ""
    if (
        not isinstance(query.message, Message)
        or not available(query.message)
        or query.message.chat.id != query.from_user.id
    ):
        await query.answer("Недоступно.", show_alert=True)
        return
    if re.fullmatch(r"(dyes|dno)_[A-Za-z0-9_-]{43}", code):
        accept = code.startswith("dyes_")
        token = code.split("_", 1)[1]
        if not await consent(token, query.from_user.id, accept):
            await query.answer("Запрос недоступен или уже завершён.", show_alert=True)
            return
        await query.answer("Согласие сохранено." if accept else "Отправка отменена.")
        if accept:
            await query.message.answer(
                "Послание придёт в назначенное время. До отправки можно отказаться.",
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[
                        [InlineKeyboardButton(text="Отказаться", callback_data="dno_" + token)]
                    ]
                ),
            )
        return
    if code == "menu_support":
        await query.answer()
        await show_support(query.message)
        return
    if re.fullmatch(r"adm_[A-Za-z0-9_-]{43}", code):
        user = query.from_user
        success = await confirm_from_bot(
            code[4:],
            TelegramIdentity(id=user.id, first_name=user.first_name, username=user.username),
        )
        if not success:
            await query.answer("Запрос истёк или уже использован.", show_alert=True)
            return
        await query.answer("Telegram подтверждён.")
        await query.message.answer(
            "Вернитесь в исходный административный кабинет и завершите привязку. Не подтверждайте чужие запросы."
        )
        return
    if not re.fullmatch(r"(login|cancel)_[A-Za-z0-9_-]{43}", code):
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
    if not success:
        await query.answer("Запрос истёк или уже использован.", show_alert=True)
        return
    await query.answer("Вход подтверждён.")
    url = app_url(base_url(), "/constructor", "telegram=return&checkout=1")
    miniapp = app_url(base_url(), "/account")
    if url and miniapp:
        await query.message.answer(
            "✅ Вход подтверждён! Вернитесь на сайт — открытка сохранится, и сразу откроется оплата. "
            "Если Telegram открыл другой браузер, вернитесь в исходный браузер или откройте кабинет внутри Telegram.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="🌐 Вернуться на сайт", url=url)],
                    [app_button("Открыть кабинет в Telegram", miniapp)],
                ]
            ),
        )
    else:
        await query.message.answer("Вход подтверждён. Вернитесь на сайт в исходном браузере.")
