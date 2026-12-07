import re
from urllib.parse import urlsplit

from app.config import Settings

TEST_GUARD = "telegram-ngrok-only"
TEST_DATABASE = "svidanie_telegram_test"
STARS_TEST_DATABASE = "svidanie_stars_test"


def valid_test_origin(origin: str) -> bool:
    try:
        url = urlsplit(origin)
        return (
            url.scheme == "https"
            and url.hostname is not None
            and url.netloc == url.hostname
            and "." in url.hostname
            and url.hostname.endswith(
                (".ngrok-free.app", ".ngrok-free.dev", ".ngrok.app", ".ngrok.dev", ".ngrok.io")
            )
            and origin == f"https://{url.hostname}"
        )
    except ValueError:
        return False


def manual_test_environment(config: Settings) -> bool:
    return (
        config.deployment_mode == "local"
        and config.postgres_db
        == (STARS_TEST_DATABASE if config.telegram_api_test else TEST_DATABASE)
        and (
            (
                config.payment_mode == "disabled"
                and not config.yookassa_shop_id
                and not config.yookassa_secret_key
                and not config.payment_test_refunds_enabled
            )
            or (
                config.payment_mode == "yookassa_test"
                and bool(config.yookassa_shop_id)
                and config.yookassa_secret_key.startswith("test_")
            )
        )
        and config.payment_test_guard == TEST_GUARD
        and config.bot_enabled
        and config.telegram_auth_enabled
        and config.auth_cookie_secure
        and config.payment_return_origin == config.auth_origins
        and valid_test_origin(config.auth_origins)
        and 0 < config.telegram_test_user_id < 2**52
        and bool(re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", config.telegram_bot_token))
        and bool(re.fullmatch(r"[A-Za-z0-9_]{5,32}", config.telegram_bot_username))
        and not config.payment_live_approved
        and not config.payment_fiscal_external_confirmed
        and (
            (
                config.telegram_api_test
                and config.payment_mode == "disabled"
                and config.telegram_stars_enabled
            )
            or (
                not config.telegram_api_test
                and not config.telegram_stars_enabled
                and not config.telegram_stars_refunds_enabled
            )
        )
    )


def creator_allowed(config: Settings, telegram_id: int) -> bool:
    return config.payment_test_guard != TEST_GUARD or (
        manual_test_environment(config) and telegram_id == config.telegram_test_user_id
    )
