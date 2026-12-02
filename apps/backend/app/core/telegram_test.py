import re
from urllib.parse import urlsplit

from app.config import Settings

TEST_GUARD = "telegram-ngrok-only"
TEST_DATABASE = "svidanie_telegram_test"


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


def manual_test_payments(config: Settings) -> bool:
    return (
        config.deployment_mode == "local"
        and config.postgres_db == TEST_DATABASE
        and config.payment_mode == "mock"
        and config.payment_test_guard == TEST_GUARD
        and config.bot_enabled
        and config.telegram_auth_enabled
        and config.auth_cookie_secure
        and config.payment_return_origin == config.auth_origins
        and valid_test_origin(config.auth_origins)
        and 0 < config.telegram_test_user_id < 2**52
        and bool(re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", config.telegram_bot_token))
        and bool(re.fullmatch(r"[A-Za-z0-9_]{5,32}", config.telegram_bot_username))
        and not config.yookassa_secret_key
        and not config.telegram_stars_enabled
    )


def creator_allowed(config: Settings, telegram_id: int) -> bool:
    return config.payment_test_guard != TEST_GUARD or (
        manual_test_payments(config) and telegram_id == config.telegram_test_user_id
    )
