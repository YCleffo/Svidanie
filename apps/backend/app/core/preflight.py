"""Fail closed on unsafe production configuration before running migrations."""

import re
from urllib.parse import urlsplit

from app.config import Settings, settings
from app.core.telegram_test import TEST_GUARD, manual_test_payments


def validate(config: Settings) -> None:
    if config.deployment_mode == "local":
        if config.payment_test_guard == TEST_GUARD and not manual_test_payments(config):
            raise RuntimeError("Invalid Telegram test configuration")
        return
    if config.deployment_mode != "production":
        raise RuntimeError("Unknown deployment mode")
    origin = config.auth_origins
    try:
        parsed = urlsplit(origin)
        valid_origin = (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and not parsed.path
            and not parsed.query
            and not parsed.fragment
            and origin == f"https://{parsed.netloc}"
            and "," not in origin
            and not any(c.isspace() for c in origin)
        )
        _ = parsed.port
    except ValueError:
        valid_origin = False
    if not valid_origin or not config.auth_cookie_secure:
        raise RuntimeError("Production requires one canonical HTTPS origin and secure cookies")
    if config.payment_return_origin != origin:
        raise RuntimeError("Payment return origin must match canonical origin")
    if len(config.postgres_password) < 24 or config.postgres_password in (
        "unused-file-secret",
        "replace-with-random-local-password",
    ):
        raise RuntimeError("Production database secret is missing or unsafe")
    if (
        config.payment_mode not in ("disabled", "yookassa_test", "yookassa_live")
        or config.payment_test_guard
    ):
        raise RuntimeError("Synthetic payment modes are prohibited in production")
    if config.payment_test_refunds_enabled and config.payment_mode != "yookassa_test":
        raise RuntimeError("Test refunds require the test shop")
    if config.telegram_stars_refunds_enabled and not config.telegram_stars_enabled:
        raise RuntimeError("Stars refunds require Stars checkout")
    if config.telegram_stars_enabled and not (config.telegram_auth_enabled and config.bot_enabled):
        raise RuntimeError("Stars requires configured Telegram identity and enabled bot")
    if config.telegram_auth_enabled and (
        not config.telegram_bot_token
        or config.telegram_bot_token == "synthetic-test-token"
        or not re.fullmatch(r"[A-Za-z0-9_]{5,32}", config.telegram_bot_username)
    ):
        raise RuntimeError("Production Telegram secret is missing or synthetic")


if __name__ == "__main__":
    validate(settings)
    print("DEPLOYMENT_PREFLIGHT_PASS")
