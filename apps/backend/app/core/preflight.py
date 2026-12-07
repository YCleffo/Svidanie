"""Fail closed on unsafe production configuration before running migrations."""

import re
from urllib.parse import urlsplit

from app.config import Settings, settings
from app.core.telegram_test import TEST_GUARD, manual_test_environment
from app.payments.credentials import has_vault, vault
from app.payments.provider import configured_mode


def validate(config: Settings) -> None:
    if has_vault(config):
        try:
            vault(config)
        except (ValueError, UnicodeError):
            raise RuntimeError("Invalid merchant vault encryption key") from None
    if config.deployment_mode == "local":
        if (
            config.telegram_api_test
            or config.telegram_stars_enabled
            or config.telegram_stars_refunds_enabled
        ) and not (config.telegram_api_test and manual_test_environment(config)):
            raise RuntimeError("Local Stars require an isolated Telegram test API environment")
        if config.payment_test_guard == TEST_GUARD and not manual_test_environment(config):
            raise RuntimeError("Invalid Telegram test configuration")
        if config.payment_mode not in ("disabled", "mock", "yookassa_test", "yookassa_live"):
            raise RuntimeError("Unknown payment mode")
        if config.payment_mode != "disabled" and configured_mode(config) != config.payment_mode:
            raise RuntimeError("Payment configuration is incomplete or unsafe")
        if config.payment_test_refunds_enabled and config.payment_mode != "yookassa_test":
            raise RuntimeError("Test refunds require the test shop")
        return
    if config.telegram_api_test:
        raise RuntimeError("Telegram test API is prohibited in production")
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
    if config.payment_mode not in ("disabled", "yookassa_live") or config.payment_test_guard:
        raise RuntimeError("Test and synthetic payment modes are prohibited in production")
    if config.payment_mode == "yookassa_live" and configured_mode(config) != "yookassa_live":
        # A server can boot before owners have entered merchant credentials, but only with all live policy gates already approved.
        candidate = config.model_copy(
            update={"yookassa_shop_id": "vault", "yookassa_secret_key": "live_pending"}
        )
        if not (
            has_vault(config)
            and not config.yookassa_shop_id
            and not config.yookassa_secret_key
            and configured_mode(candidate) == "yookassa_live"
        ):
            raise RuntimeError("Production payment configuration is incomplete or unsafe")
    if config.payment_test_refunds_enabled:
        raise RuntimeError("Test refunds are prohibited in production")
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
