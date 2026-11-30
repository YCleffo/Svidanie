import pytest

from app.config import Settings
from bot.main import validate_bot_setup, verify_bot_username


def config() -> Settings:
    return Settings(
        deployment_mode="production",
        auth_origins="https://loventra.example",
        telegram_auth_enabled=True,
        telegram_bot_username="LoventraBot",
    )


def test_valid_setup() -> None:
    validate_bot_setup(config(), "https://loventra.example/account")
    verify_bot_username("LoventraBot", "loventrabot")


@pytest.mark.parametrize(
    "url",
    [
        "http://loventra.example/account",
        "https://other.example/account",
        "https://loventra.example/account?x=1",
        "https://user@loventra.example/account",
    ],
)
def test_invalid_url(url: str) -> None:
    with pytest.raises(RuntimeError):
        validate_bot_setup(config(), url)


def test_wrong_identity() -> None:
    with pytest.raises(RuntimeError):
        verify_bot_username("LoventraBot", "OtherBot")
    with pytest.raises(RuntimeError):
        verify_bot_username("LoventraBot", None)
