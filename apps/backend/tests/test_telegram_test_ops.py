"""Local test-stand configuration checks without contacting Telegram or Docker."""

import subprocess
import sys
from pathlib import Path

import pytest

OPS = Path(__file__).resolve().parents[3] / "scripts" / "ops"


@pytest.mark.parametrize(
    ("snippet", "expected"),
    [
        (
            "m.test_token({'TELEGRAM_TEST_BOT_TOKEN': '123456:test-fixture', 'TELEGRAM_BOT_TOKEN': '123456:rotated-fixture'})",
            False,
        ),
        ("m.test_token({'TELEGRAM_TEST_BOT_TOKEN': 'not-a-token'})", False),
        (
            "m.test_token({'TELEGRAM_TEST_BOT_TOKEN': '123456:test-fixture', 'TELEGRAM_BOT_TOKEN': '987654:main-fixture'})",
            True,
        ),
        (
            "m.validate_details({'TELEGRAM_TEST_USER_ID': '42', 'TELEGRAM_TEST_ORIGIN': 'https://fixture.ngrok-free.dev'})",
            True,
        ),
        (
            "m.validate_details({'TELEGRAM_TEST_USER_ID': '0', 'TELEGRAM_TEST_ORIGIN': 'https://fixture.ngrok-free.dev'})",
            False,
        ),
        (
            "m.validate_details({'TELEGRAM_TEST_USER_ID': '42', 'TELEGRAM_TEST_ORIGIN': 'https://example.org'})",
            False,
        ),
        (
            "m.validate_details({'TELEGRAM_TEST_USER_ID': '42', 'TELEGRAM_TEST_ORIGIN': 'https://fixture.ngrok-free.dev/path'})",
            False,
        ),
    ],
)
def test_manual_test_configuration(snippet: str, expected: bool) -> None:
    result = subprocess.run(
        [sys.executable, "-c", "import telegram_test as m; " + snippet],
        cwd=OPS,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (result.returncode == 0) == expected
    if not expected:
        assert "SetupError" in result.stderr


def test_manual_test_environment_ignores_working_secrets() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os; import telegram_test as m; "
            "os.environ.update(TELEGRAM_BOT_TOKEN='working-secret', "
            "YOOKASSA_SECRET_KEY='working-secret', COMPOSE_FILE='working.yml', "
            "DOCKER_HOST='tcp://remote:2375', POSTGRES_DB='working-db'); "
            "e=m.isolated_environment('123456:test-fixture','fixture_bot','42', "
            "'https://fixture.ngrok-free.dev','0'*48); "
            "assert not any(k in e for k in ('TELEGRAM_BOT_TOKEN','YOOKASSA_SECRET_KEY',"
            "'COMPOSE_FILE','DOCKER_HOST','POSTGRES_DB')); "
            "assert e['COMPOSE_PROJECT_NAME']=='svidanie-telegram-test'; "
            "assert e['TELEGRAM_TEST_BOT_TOKEN']=='123456:test-fixture'",
        ],
        cwd=OPS,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("snippet", "expected"),
    [
        ("assert m.payment_configuration({}) == ('disabled','','')", True),
        ("m.payment_configuration({'TELEGRAM_TEST_PAYMENT_MODE':'mock'})", False),
        ("m.payment_configuration({'TELEGRAM_TEST_PAYMENT_MODE':'yookassa_test'})", False),
        (
            "m.payment_configuration({'TELEGRAM_TEST_PAYMENT_MODE':'yookassa_test','YOOKASSA_TEST_SHOP_ID':'123','YOOKASSA_TEST_SECRET_KEY':'live_fixture'})",
            False,
        ),
        (
            "assert m.payment_configuration({'TELEGRAM_TEST_PAYMENT_MODE':'yookassa_test','YOOKASSA_TEST_SHOP_ID':'123','YOOKASSA_TEST_SECRET_KEY':'test_fixture'}) == ('yookassa_test','123','test_fixture')",
            True,
        ),
    ],
)
def test_payment_setup(snippet: str, expected: bool) -> None:
    test_manual_test_configuration(snippet, expected)
