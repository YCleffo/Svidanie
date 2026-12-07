# ruff: noqa: RUF001 -- Russian terminal messages.
import argparse
import json
import re
import secrets
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Any, cast
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dotenv import dotenv_values
from local_acceptance import clean_environment

ROOT = Path(__file__).resolve().parents[2]
project = "svidanie-telegram-test"
port = 18082
stars_target = False
COMPOSE = [
    "docker",
    "compose",
    "-p",
    project,
    "--env-file",
    ".env.example",
    "-f",
    "compose.yml",
    "-f",
    "compose.telegram-test.yml",
]


class SetupError(Exception):
    pass


def configuration() -> dict[str, str]:
    values = dotenv_values(ROOT / ".env", encoding="utf-8-sig", interpolate=False)
    result = {key: value.strip() for key, value in values.items() if value is not None}
    if stars_target:
        result.update(
            TELEGRAM_TEST_BOT_TOKEN=result.get("TELEGRAM_STARS_TEST_BOT_TOKEN", ""),
            TELEGRAM_TEST_USER_ID=result.get("TELEGRAM_STARS_TEST_USER_ID", ""),
            TELEGRAM_TEST_ORIGIN=result.get("TELEGRAM_STARS_TEST_ORIGIN", ""),
            TELEGRAM_TEST_PAYMENT_MODE="disabled",
        )
    return result


def required(values: dict[str, str], name: str) -> str:
    value = values.get(name, "")
    if not value:
        raise SetupError(f"Заполните {name} в локальном .env.")
    return value


def test_token(values: dict[str, str]) -> str:
    token = required(values, "TELEGRAM_TEST_BOT_TOKEN")
    # Rotating a token does not create a different bot.
    if token.split(":", 1)[0] == values.get("TELEGRAM_BOT_TOKEN", "").split(":", 1)[0]:
        raise SetupError(
            "Для стенда нужен отдельный бот. Этот токен уже указан в TELEGRAM_BOT_TOKEN."
        )
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SetupError("Проверьте формат TELEGRAM_TEST_BOT_TOKEN.")
    return token


def validate_details(values: dict[str, str]) -> tuple[str, str]:
    user_id = required(values, "TELEGRAM_TEST_USER_ID")
    origin = required(values, "TELEGRAM_TEST_ORIGIN").rstrip("/")
    if not re.fullmatch(r"[0-9]{1,16}", user_id) or not 0 < int(user_id) < 2**52:
        raise SetupError("TELEGRAM_TEST_USER_ID должен содержать числовой ID вашего аккаунта.")
    if not re.fullmatch(
        r"https://[a-z0-9.-]+\.(?:ngrok-free\.(?:app|dev)|ngrok\.(?:app|dev|io))", origin
    ):
        raise SetupError("Укажите в TELEGRAM_TEST_ORIGIN адрес HTTPS от ngrok без пути.")
    return user_id, origin


def payment_configuration(values: dict[str, str]) -> tuple[str, str, str]:
    mode = values.get("TELEGRAM_TEST_PAYMENT_MODE", "disabled")
    if mode == "disabled":
        return mode, "", ""
    if mode != "yookassa_test":
        raise SetupError("Use disabled or yookassa_test for manual testing.")
    shop = required(values, "YOOKASSA_TEST_SHOP_ID")
    key = required(values, "YOOKASSA_TEST_SECRET_KEY")
    if not re.fullmatch(r"[0-9]+", shop) or not re.fullmatch(r"test_[A-Za-z0-9_-]+", key):
        raise SetupError("A genuine YooKassa test shop ID and test_ key are required.")
    return mode, shop, key


def verify_test_shop(payment: tuple[str, str, str]) -> None:
    if payment[0] == "disabled":
        return
    import httpx

    try:
        with httpx.Client(
            auth=(payment[1], payment[2]), timeout=10, trust_env=False, follow_redirects=False
        ) as client:
            response = client.get("https://api.yookassa.ru/v3/payments", params={"limit": 1})
            response.raise_for_status()
            data = json_object(response.json())
            items = data.get("items")
            if data.get("type") != "list" or not isinstance(items, list):
                raise ValueError("Unexpected provider response")
            if any(json_object(row).get("test") is not True for row in cast(list[object], items)):
                raise ValueError("Not a test shop")
    except (httpx.HTTPError, ValueError):
        raise SetupError(
            "YooKassa test shop verification failed. Check credentials and connectivity."
        ) from None
    print("YOOKASSA_TEST_SHOP_ACCESS_PASS (read-only)")


def isolated_environment(
    token: str,
    username: str,
    user_id: str,
    origin: str,
    password: str,
    payment: tuple[str, str, str] = ("disabled", "", ""),
    credentials_key: str = "",
) -> dict[str, str]:
    if stars_target and payment[0] != "disabled":
        raise SetupError("Stars test network cannot use YooKassa.")
    return dict(
        clean_environment(),
        COMPOSE_PROJECT_NAME=project,
        POSTGRES_PASSWORD=password,
        TELEGRAM_TEST_BOT_TOKEN=token,
        TELEGRAM_TEST_BOT_USERNAME=username,
        TELEGRAM_TEST_USER_ID=user_id,
        TELEGRAM_TEST_ORIGIN=origin,
        TELEGRAM_API_TEST="true" if stars_target else "false",
        TELEGRAM_TEST_DATABASE="svidanie_stars_test" if stars_target else "svidanie_telegram_test",
        TELEGRAM_TEST_PORT=str(port),
        TELEGRAM_TEST_PYTHON_IMAGE=project + "-python:local",
        TELEGRAM_TEST_FRONTEND_IMAGE=project + "-frontend:local",
        TELEGRAM_TEST_PAYMENT_MODE=payment[0],
        YOOKASSA_TEST_SHOP_ID=payment[1],
        YOOKASSA_TEST_SECRET_KEY=payment[2],
        TELEGRAM_TEST_REFUNDS_ENABLED="true" if payment[0] == "yookassa_test" else "false",
        TELEGRAM_TEST_CREDENTIALS_KEY=credentials_key,
    )


def verify_compose_config(env: dict[str, str]) -> None:
    # Never print the resolved config: it contains test credentials.
    result = subprocess.run(
        [*COMPOSE, "config", "--format", "json"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise SetupError("Не удалось проверить конфигурацию тестового Compose.")
    config: dict[str, Any] = json.loads(result.stdout)
    services = config["services"]
    if (
        config["name"] != project
        or any(
            not v["name"].startswith(project + "_") or v.get("external")
            for v in config["volumes"].values()
        )
        or any(
            not n["name"].startswith(project + "_") or n.get("external")
            for n in config["networks"].values()
        )
        or any(s.get("network_mode") or s.get("privileged") for s in services.values())
        or any(s.get("ports") for name, s in services.items() if name != "nginx")
    ):
        raise SetupError("Нарушена изоляция ресурсов тестового стенда.")
    ports = services["nginx"]["ports"]
    if len(ports) != 1 or ports[0]["published"] != str(port) or ports[0]["host_ip"] != "127.0.0.1":
        raise SetupError("Тестовый HTTP-порт должен быть доступен только локально.")
    for name in ("backend", "bot"):
        service = services[name]
        settings = service["environment"]
        expected = {
            "POSTGRES_HOST": "postgres",
            "POSTGRES_DB": env["TELEGRAM_TEST_DATABASE"],
            "POSTGRES_PASSWORD": env["POSTGRES_PASSWORD"],
            "TELEGRAM_BOT_TOKEN": env["TELEGRAM_TEST_BOT_TOKEN"],
            "TELEGRAM_TEST_USER_ID": env["TELEGRAM_TEST_USER_ID"],
            "AUTH_ORIGINS": env["TELEGRAM_TEST_ORIGIN"],
            "AUTH_COOKIE_SECURE": "true",
            "PAYMENT_MODE": env["TELEGRAM_TEST_PAYMENT_MODE"],
            "PAYMENT_TEST_GUARD": "telegram-ngrok-only",
            "TELEGRAM_API_TEST": env["TELEGRAM_API_TEST"],
            "TELEGRAM_STARS_ENABLED": env["TELEGRAM_API_TEST"],
            "TELEGRAM_STARS_REFUNDS_ENABLED": env["TELEGRAM_API_TEST"],
            "PAYMENT_TEST_REFUNDS_ENABLED": env["TELEGRAM_TEST_REFUNDS_ENABLED"],
            "PAYMENT_LIVE_APPROVED": "false",
            "YOOKASSA_SHOP_ID": env["YOOKASSA_TEST_SHOP_ID"],
            "YOOKASSA_SECRET_KEY": env["YOOKASSA_TEST_SECRET_KEY"],
            "METRICA_CLIENT_SECRET": "",
            "PAYMENT_CREDENTIALS_KEY": env["TELEGRAM_TEST_CREDENTIALS_KEY"],
        }
        if service["image"] != env["TELEGRAM_TEST_PYTHON_IMAGE"] or any(
            settings.get(key) != value for key, value in expected.items()
        ):
            raise SetupError("Небезопасная конфигурация тестового backend/bot.")
    if services["postgres"]["environment"]["POSTGRES_DB"] != env["TELEGRAM_TEST_DATABASE"]:
        raise SetupError("Тестовый PostgreSQL должен использовать отдельную базу.")
    for name in ("backend", "postgres"):
        if any(m.get("type") != "volume" for m in services[name].get("volumes", [])):
            raise SetupError("Тестовые данные не должны монтироваться из рабочих каталогов.")
    if services["frontend"]["image"] != env["TELEGRAM_TEST_FRONTEND_IMAGE"]:
        raise SetupError("Ожидается отдельный frontend-образ.")


def doctor(values: dict[str, str]) -> None:
    # Read-only: no credentials are printed, no bot API or tunnel is contacted,
    # no containers, volumes or password files are created.
    fixture = isolated_environment(
        "123456:fictional-fixture",
        "fixture_bot",
        "42",
        "https://fixture.ngrok-free.dev",
        "0" * 48,
    )
    verify_compose_config(fixture)
    check_tunnel_port()
    print("TELEGRAM_TEST_ISOLATION_PASS")
    if not shutil.which("ngrok"):
        raise SetupError("ngrok не найден в PATH.")
    print("NGROK_INSTALLED")
    missing = [
        name
        for name in ("TELEGRAM_TEST_BOT_TOKEN", "TELEGRAM_TEST_USER_ID", "TELEGRAM_TEST_ORIGIN")
        if not values.get(name)
    ]
    if missing:
        raise SetupError("Не настроен тестовый стенд: " + ", ".join(missing))
    test_token(values)
    validate_details(values)
    payment_configuration(values)
    print("TELEGRAM_TEST_CONFIG_PASS (локально; реальные клиент и HTTPS ещё не проверены)")


def json_request(url: str) -> object:
    with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=15) as response:
        return json.load(response)


def json_object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return cast(dict[str, object], value)


def telegram(token: str, method: str) -> object:
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SetupError("Проверьте формат TELEGRAM_TEST_BOT_TOKEN.")
    try:
        prefix = "test/" if stars_target else ""
        data = json_object(json_request(f"https://api.telegram.org/bot{token}/{prefix}{method}"))
    except HTTPError as exc:
        if exc.code == 409:
            raise SetupError("Этот бот уже получает обновления в другом процессе.") from None
        raise SetupError(f"Telegram отклонил запрос {method} (HTTP {exc.code}).") from None
    except (OSError, ValueError):
        raise SetupError(f"Не удалось получить ответ Telegram на запрос {method}.") from None
    if data.get("ok") is not True:
        raise SetupError(f"Telegram отклонил запрос {method}.")
    return data.get("result")


def check_webhook(token: str) -> None:
    result = cast(dict[str, object], telegram(token, "getWebhookInfo"))
    if result.get("url"):
        raise SetupError("У бота настроен вебхук. Возьмите отдельного тестового бота.")


def identify(token: str) -> None:
    check_webhook(token)
    updates = cast(list[dict[str, object]], telegram(token, "getUpdates"))
    senders: dict[int, str] = {}
    for update in updates:
        raw = update.get("message")
        if not isinstance(raw, dict):
            continue
        message = cast(dict[str, object], raw)
        if message.get("text") != "/start":
            continue
        chat = cast(dict[str, object], message.get("chat", {}))
        sender = cast(dict[str, object], message.get("from", {}))
        user_id = sender.get("id")
        if chat.get("type") == "private" and isinstance(user_id, int):
            senders[user_id] = str(sender.get("username") or "")
    if not senders:
        raise SetupError(
            "Откройте личный чат с тестовым ботом, отправьте /start и повторите команду."
        )
    for user_id, username in senders.items():
        print(f"TELEGRAM_TEST_USER_ID={user_id}" + (f"  (@{username})" if username else ""))


def database_password() -> str:
    path = ROOT / (".env.stars-test" if stars_target else ".env.telegram-test")
    try:
        with path.open("x", encoding="utf-8") as stream:
            stream.write("POSTGRES_PASSWORD=" + secrets.token_hex(24) + "\n")
    except FileExistsError:
        pass
    value = dotenv_values(path, encoding="utf-8", interpolate=False).get("POSTGRES_PASSWORD")
    if not value or not re.fullmatch(r"[0-9a-f]{48}", value):
        raise SetupError("В .env.telegram-test нет пароля отдельной тестовой базы.")
    return value


def credentials_key() -> str:
    from cryptography.fernet import Fernet

    # Use a persistent key independent from the main environment.
    database_password()
    path = ROOT / (".env.stars-test" if stars_target else ".env.telegram-test")
    values = dotenv_values(path, encoding="utf-8", interpolate=False)
    key = values.get("PAYMENT_CREDENTIALS_KEY")
    if not key:
        key = Fernet.generate_key().decode("ascii")
        with path.open("a", encoding="utf-8") as stream:
            stream.write("\nPAYMENT_CREDENTIALS_KEY=" + key + "\n")
    Fernet(key.encode("ascii"))
    return key


def compose(*arguments: str, env: dict[str, str] | None = None) -> None:
    subprocess.run(
        [*COMPOSE, *arguments],
        cwd=ROOT,
        env=env if env is not None else clean_environment(),
        check=True,
    )


def check_tunnel_port() -> None:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            pass
    except OSError:
        return
    result = subprocess.run(
        [*COMPOSE, "port", "nginx", "80"],
        cwd=ROOT,
        env=clean_environment(),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode or result.stdout.strip() != f"127.0.0.1:{port}":
        raise SetupError(f"Порт {port} занят другим приложением.")


def tunnel(values: dict[str, str]) -> None:
    check_tunnel_port()
    env = clean_environment()
    if token := values.get("NGROK_AUTHTOKEN"):
        env["NGROK_AUTHTOKEN"] = token
    subprocess.run(
        ["ngrok", "http", f"http://127.0.0.1:{port}", "--inspect=false"],
        cwd=ROOT,
        env=env,
        check=True,
    )


def start(values: dict[str, str], origin_override: str | None = None) -> None:
    if origin_override:
        values = {**values, "TELEGRAM_TEST_ORIGIN": origin_override}
    token = test_token(values)
    user_id, origin = validate_details(values)
    check_tunnel_port()
    info = cast(dict[str, object], telegram(token, "getMe"))
    username = info.get("username")
    if not isinstance(username, str) or not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username):
        raise SetupError("Telegram не вернул имя тестового бота.")
    check_webhook(token)
    payment = payment_configuration(values)
    verify_test_shop(payment)
    env = isolated_environment(
        token, username, user_id, origin, database_password(), payment, credentials_key()
    )
    verify_compose_config(env)
    compose(
        "up",
        "-d",
        "--build",
        "--wait",
        "--wait-timeout",
        "180",
        "postgres",
        "backend",
        "frontend",
        "nginx",
        env=env,
    )
    for attempt in range(3):
        if attempt:
            time.sleep(5)
        try:
            ready = json_object(json_request(origin + "/api/ready"))
            payment_status = json_object(json_request(origin + "/api/payments/config"))
            stars_status = json_object(json_request(origin + "/api/payments/stars/config"))
            if (
                ready.get("database") == "connected"
                and payment_status.get("mode")
                in (payment[0], "yookassa_test" if not stars_target else "disabled")
                and stars_status.get("available") is stars_target
            ):
                break
        except (OSError, ValueError):
            continue
    else:
        raise SetupError(
            "По адресу ngrok не найден тестовый стенд. Проверьте туннель и URL в .env."
        )
    if stars_target:
        compose("exec", "-T", "backend", "python", "-m", "app.payments.stars_test_setup", env=env)
    compose("up", "-d", "--no-build", "--wait", "bot", env=env)
    print(f"Откройте https://t.me/{username} и отправьте /start.")
    print(f"Сайт тестового стенда: {origin}")


def main() -> None:
    global project, port, stars_target
    parser = argparse.ArgumentParser(description="Отдельный тестовый стенд Lovrenta")
    parser.add_argument(
        "action", choices=("doctor", "provider", "tunnel", "identify", "start", "logs", "stop")
    )
    parser.add_argument("--origin", help="HTTPS-адрес текущего туннеля для команды start")
    parser.add_argument(
        "--stars", action="store_true", help="Use the isolated Telegram test network and XTR"
    )
    args = parser.parse_args()
    stars_target = bool(args.stars)
    if stars_target:
        project = "svidanie-stars-test"
        port = 18083
        COMPOSE[3] = project
    action = str(args.action)
    if args.origin and action != "start":
        parser.error("--origin используется только с командой start")
    values = configuration()
    try:
        if action == "doctor":
            doctor(values)
        elif action == "provider":
            payment = payment_configuration(values)
            if payment[0] == "disabled":
                raise SetupError("Set TELEGRAM_TEST_PAYMENT_MODE=yookassa_test first.")
            verify_test_shop(payment)
        elif action == "tunnel":
            tunnel(values)
        elif action == "identify":
            identify(test_token(values))
        elif action == "start":
            start(values, args.origin)
        elif action == "logs":
            compose("logs", "--tail", "30", "backend", "bot", "nginx")
        else:
            compose("down")
    except SetupError as exc:
        raise SystemExit(str(exc)) from None
    except FileNotFoundError as exc:
        raise SystemExit(f"Команда недоступна: {exc.filename}") from None
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from None
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
