import pytest

from bot.menu import COMMANDS, app_url, menu_keyboard


def test_bot_menu_routes() -> None:
    menu = menu_keyboard("https://lovrenta.example/account")
    assert menu is not None
    assert [row[0].web_app.url for row in menu.inline_keyboard[:3] if row[0].web_app] == [
        "https://lovrenta.example/constructor",
        "https://lovrenta.example/account",
        "https://lovrenta.example/partners",
    ]
    assert menu.inline_keyboard[3][0].callback_data == "menu_support"
    assert menu.inline_keyboard[4][0].url == "https://lovrenta.example/"
    assert {item.command for item in COMMANDS} == {
        "start",
        "menu",
        "create",
        "cards",
        "referral",
        "support",
        "paysupport",
        "help",
    }


@pytest.mark.parametrize(
    "url",
    [
        "",
        "http://lovrenta.example",
        "https://user@lovrenta.example",
        "https://lovrenta.example?bad=1",
        "https://lovrenta.example#bad",
    ],
)
def test_invalid_menu_url(url: str) -> None:
    assert menu_keyboard(url) is None


def test_referral_url() -> None:
    assert app_url("https://lovrenta.example/account", "/account", "ref=" + "a" * 24) == (
        "https://lovrenta.example/account?ref=" + "a" * 24
    )
