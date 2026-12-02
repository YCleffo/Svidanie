import pytest

from app.config import Settings
from app.core.preflight import validate


def production(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "deployment_mode": "production",
        "auth_origins": "https://loventra.example",
        "payment_return_origin": "https://loventra.example",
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
        {"auth_origins": "http://loventra.example"},
        {"auth_origins": "https://a.example,https://b.example"},
        {"auth_origins": "https://user@loventra.example"},
        {"auth_origins": "https://loventra.example/path"},
        {"auth_origins": "https://loventra.example:invalid"},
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
