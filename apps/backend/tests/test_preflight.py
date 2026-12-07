import pytest

from app.config import Settings
from app.core.preflight import validate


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
        {"payment_mode": "yookassa_test"},
        {"payment_mode": "yookassa_live"},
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


@pytest.mark.parametrize("origin", ["http://localhost:8077", "https://fixture.ngrok-free.dev"])
def test_mock_uses_normal_local_configuration(origin: str) -> None:
    from app.payments.provider import configured_mode

    config = Settings(
        deployment_mode="local",
        postgres_db="svidanie",
        payment_mode="mock",
        telegram_bot_token="123456:fixture",
        telegram_bot_username="fixture_bot",
        telegram_auth_enabled=True,
        bot_enabled=True,
        auth_origins=origin,
        payment_return_origin=origin,
    )
    validate(config)
    assert configured_mode(config) == "mock"
    for overrides in (
        {"deployment_mode": "production"},
        {"deployment_mode": "unknown"},
        {"payment_live_approved": True},
        {"payment_fiscal_external_confirmed": True},
        {"telegram_stars_enabled": True},
        {"telegram_stars_refunds_enabled": True},
    ):
        bad = config.model_copy(update=overrides)
        assert configured_mode(bad) == "disabled"
        with pytest.raises(RuntimeError):
            validate(bad)


def test_no_separate_provider_in_normal_runtime() -> None:
    from app.payments.provider import configured_mode

    config = Settings(
        deployment_mode="local",
        payment_mode="yookassa_test",
        payment_return_origin="https://example.invalid",
        yookassa_shop_id="123",
        yookassa_secret_key="test_fixture",
    )
    assert configured_mode(config) == "disabled"
    with pytest.raises(RuntimeError):
        validate(config)
    fixture = config.model_copy(
        update={
            "payment_test_guard": "isolated-ci-only",
            "telegram_bot_token": "synthetic-test-token",
        }
    )
    validate(fixture)
    assert configured_mode(fixture) == "yookassa_test"
    live = production(
        payment_mode="yookassa_live",
        yookassa_shop_id="123",
        yookassa_secret_key="live_fixture",
        payment_live_approved=True,
        payment_fiscal_external_confirmed=True,
    )
    validate(live)
    assert configured_mode(live) == "yookassa_live"


@pytest.mark.anyio
async def test_bot_always_uses_normal_api() -> None:
    from app.core.telegram import make_bot

    async with make_bot(Settings(telegram_bot_token="123456:fixture")) as bot:
        assert (
            bot.session.api.api_url("123:fixture", "getMe")
            == "https://api.telegram.org/bot123:fixture/getMe"
        )
