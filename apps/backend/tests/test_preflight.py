import pytest

from app.config import Settings
from app.core.preflight import validate
from app.core.telegram_test import creator_allowed, manual_test_payments


def production(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "deployment_mode": "production",
        "auth_origins": "https://lovrenta.example",
        "payment_return_origin": "https://lovrenta.example",
        "auth_cookie_secure": True,
        "postgres_password": "fixture-long-password-not-a-real-secret",
        "payment_mode": "disabled",
        "payment_test_guard": "",
        "telegram_auth_enabled": False,
    }
    values.update(overrides)
    return Settings.model_validate(values)


def test_local_and_production() -> None:
    validate(Settings(deployment_mode="local"))
    validate(production())


@pytest.mark.parametrize(
    "overrides",
    [
        {"deployment_mode": "unknown"},
        {"auth_cookie_secure": False},
        {"auth_origins": "http://lovrenta.example"},
        {"auth_origins": "https://a.example,https://b.example"},
        {"auth_origins": "https://user@lovrenta.example"},
        {"auth_origins": "https://lovrenta.example/path"},
        {"auth_origins": "https://lovrenta.example:invalid"},
        {"payment_return_origin": "https://other.example"},
        {"postgres_password": "short"},
        {"postgres_password": "replace-with-random-local-password"},
        {"payment_mode": "mock"},
        {"payment_test_guard": "isolated-ci-only"},
        {"telegram_auth_enabled": True, "telegram_bot_token": "synthetic-test-token"},
        {"telegram_stars_enabled": True},
        {
            "telegram_stars_enabled": True,
            "telegram_auth_enabled": True,
            "telegram_bot_token": "fixture-token",
            "telegram_bot_username": "fixture_bot",
            "bot_enabled": False,
        },
        {"telegram_stars_refunds_enabled": True},
    ],
)
def test_production_rejects_unsafe_config(overrides: dict[str, object]) -> None:
    with pytest.raises(RuntimeError):
        validate(production(**overrides))


def telegram_test(**overrides: object) -> Settings:
    origin = "https://fixture.ngrok-free.dev"
    values: dict[str, object] = {
        "deployment_mode": "local",
        "postgres_db": "svidanie_telegram_test",
        "payment_mode": "mock",
        "payment_test_guard": "telegram-ngrok-only",
        "telegram_bot_token": "123456:fictional-fixture",
        "telegram_bot_username": "fixture_bot",
        "telegram_test_user_id": 42,
        "bot_enabled": True,
        "telegram_auth_enabled": True,
        "auth_cookie_secure": True,
        "auth_origins": origin,
        "payment_return_origin": origin,
        "yookassa_secret_key": "",
        "telegram_stars_enabled": False,
    }
    values.update(overrides)
    return Settings.model_validate(values)


def test_telegram_test_runs_for_only_the_configured_creator() -> None:
    config = telegram_test()
    validate(config)
    assert manual_test_payments(config)
    assert creator_allowed(config, 42)
    assert not creator_allowed(config, 43)
    assert creator_allowed(production(), 43)


@pytest.mark.parametrize(
    "overrides",
    [
        {"deployment_mode": "production"},
        {"postgres_db": "svidanie"},
        {"auth_cookie_secure": False},
        {"auth_origins": "https://example.com", "payment_return_origin": "https://example.com"},
        {"payment_return_origin": "https://other.ngrok-free.dev"},
        {"telegram_test_user_id": 0},
        {"telegram_bot_token": "synthetic-test-token"},
        {"telegram_stars_enabled": True},
        {"yookassa_secret_key": "test_fixture"},
    ],
)
def test_telegram_test_rejects_misconfigured_stand(overrides: dict[str, object]) -> None:
    config = telegram_test(**overrides)
    assert not manual_test_payments(config)
    assert not creator_allowed(config, 42)
    with pytest.raises(RuntimeError):
        validate(config)
