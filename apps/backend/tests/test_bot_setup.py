from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.filters import CommandObject
from aiogram.types import Chat, Message

from app.config import Settings
from bot import handlers
from bot.main import validate_bot_setup, verify_bot_username


def config() -> Settings:
    return Settings(
        deployment_mode="production",
        auth_origins="https://lovrenta.example",
        telegram_auth_enabled=True,
        telegram_bot_username="LovrentaBot",
    )


def test_valid_setup() -> None:
    validate_bot_setup(config(), "https://lovrenta.example/account")
    verify_bot_username("LovrentaBot", "lovrentabot")


@pytest.mark.parametrize(
    "url",
    [
        "http://lovrenta.example/account",
        "https://other.example/account",
        "https://lovrenta.example/account?x=1",
        "https://user@lovrenta.example/account",
    ],
)
def test_invalid_url(url: str) -> None:
    with pytest.raises(RuntimeError):
        validate_bot_setup(config(), url)


def test_wrong_identity() -> None:
    with pytest.raises(RuntimeError):
        verify_bot_username("LovrentaBot", "OtherBot")
    with pytest.raises(RuntimeError):
        verify_bot_username("LovrentaBot", None)


@pytest.mark.anyio
@pytest.mark.parametrize("chat_id", [42, 43])
async def test_start_accepts_multiple_accounts(
    monkeypatch: pytest.MonkeyPatch, chat_id: int
) -> None:
    config = Settings(
        deployment_mode="local",
        postgres_db="svidanie",
        auth_origins="https://fixture.ngrok-free.app",
        payment_return_origin="https://fixture.ngrok-free.app",
        payment_mode="mock",
        auth_cookie_secure=True,
        bot_enabled=True,
        telegram_auth_enabled=True,
        telegram_bot_token="123456:fixture",
        telegram_bot_username="fixture_bot",
    )
    monkeypatch.setattr(handlers, "telegram_settings", lambda: config)
    answer = AsyncMock()
    show_menu = AsyncMock()
    monkeypatch.setattr(Message, "answer", answer)
    monkeypatch.setattr(handlers, "show_menu", show_menu)
    message = Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=chat_id, type="private"),
        text="/start",
    )
    await handlers.start(message, CommandObject(command="start"))
    show_menu.assert_awaited_once_with(message)
    answer.assert_not_awaited()
