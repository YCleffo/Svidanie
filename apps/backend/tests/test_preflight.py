import pytest

from app.config import Settings
from app.core.preflight import validate
from app.core.telegram_test import creator_allowed, manual_test_environment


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


def telegram_test(**overrides: object) -> Settings:
    origin = "https://fixture.ngrok-free.dev"
    values: dict[str, object] = {
        "deployment_mode": "local",
        "postgres_db": "svidanie_telegram_test",
        "payment_mode": "disabled",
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
    assert manual_test_environment(config)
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
        {"payment_mode": "mock"},
        {"payment_mode": "yookassa_test"},
        {"payment_test_refunds_enabled": True},
    ],
)
def test_telegram_test_rejects_misconfigured_stand(overrides: dict[str, object]) -> None:
    config = telegram_test(**overrides)
    assert not manual_test_environment(config)
    assert not creator_allowed(config, 42)
    with pytest.raises(RuntimeError):
        validate(config)


def test_manual_sandbox_and_production_payment_gates() -> None:
    from app.payments.provider import configured_mode

    config = telegram_test(
        payment_mode="yookassa_test",
        yookassa_shop_id="123456",
        yookassa_secret_key="test_fixture",
        payment_test_refunds_enabled=True,
    )
    validate(config)
    assert configured_mode(config) == "yookassa_test"
    assert creator_allowed(config, 42) and not creator_allowed(config, 43)
    for update in (
        {"yookassa_secret_key": "live_fixture"},
        {"payment_mode": "yookassa_live"},
        {"telegram_stars_enabled": True},
        {"payment_live_approved": True},
    ):
        bad = config.model_copy(update=update)
        assert configured_mode(bad) == "disabled"
        with pytest.raises(RuntimeError):
            validate(bad)
    with pytest.raises(RuntimeError):
        validate(
            production(
                payment_mode="yookassa_test",
                yookassa_shop_id="123456",
                yookassa_secret_key="test_fixture",
            )
        )
    live = production(
        payment_mode="yookassa_live",
        yookassa_shop_id="123456",
        yookassa_secret_key="live_fixture",
        payment_live_approved=True,
        payment_fiscal_external_confirmed=True,
    )
    validate(live)
    assert configured_mode(live) == "yookassa_live"


def test_stars_sandbox_is_separate_and_production_rejects_test_api() -> None:
    from app.core.telegram import TEST_API, make_bot

    config = telegram_test(
        postgres_db="svidanie_stars_test",
        telegram_api_test=True,
        telegram_stars_enabled=True,
        telegram_stars_refunds_enabled=True,
    )
    validate(config)
    assert creator_allowed(config, 42) and not creator_allowed(config, 43)
    assert (
        TEST_API.api_url("123:fixture", "getMe")
        == "https://api.telegram.org/bot123:fixture/test/getMe"
    )
    assert (
        TEST_API.file_url("123:fixture", "file")
        == "https://api.telegram.org/file/bot123:fixture/test/file"
    )
    wrong_database = config.model_copy(update={"postgres_db": "svidanie_telegram_test"})
    with pytest.raises(RuntimeError):
        make_bot(wrong_database)
    with pytest.raises(RuntimeError):
        validate(production(telegram_api_test=True))


@pytest.mark.anyio
async def test_stars_bot_uses_only_test_transport() -> None:
    from app.core.telegram import TEST_API, make_bot

    config = telegram_test(
        postgres_db="svidanie_stars_test",
        telegram_api_test=True,
        telegram_stars_enabled=True,
    )
    async with make_bot(config) as bot:
        assert bot.session.api == TEST_API
