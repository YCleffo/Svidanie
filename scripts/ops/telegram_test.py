# ruff: noqa: RUF001 -- Russian terminal messages.
import argparse
import json
import os
import re
import secrets
import socket
import subprocess
import time
from pathlib import Path
from typing import cast
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "svidanie-telegram-test"
PORT = 18082
COMPOSE = [
    "docker",
    "compose",
    "-p",
    PROJECT,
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
    return {key: value.strip() for key, value in values.items() if value is not None}


def required(values: dict[str, str], name: str) -> str:
    value = values.get(name, "")
    if not value:
        raise SetupError(f"Заполните {name} в локальном .env.")
    return value


def test_token(values: dict[str, str]) -> str:
    token = required(values, "TELEGRAM_TEST_BOT_TOKEN")
    if token == values.get("TELEGRAM_BOT_TOKEN"):
        raise SetupError(
            "Для стенда нужен отдельный бот. Этот токен уже указан в TELEGRAM_BOT_TOKEN."
        )
    return token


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
        data = json_object(json_request(f"https://api.telegram.org/bot{token}/{method}"))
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
    path = ROOT / ".env.telegram-test"
    try:
        with path.open("x", encoding="utf-8") as stream:
            stream.write("POSTGRES_PASSWORD=" + secrets.token_hex(24) + "\n")
    except FileExistsError:
        pass
    value = dotenv_values(path, encoding="utf-8", interpolate=False).get("POSTGRES_PASSWORD")
    if not value or not re.fullmatch(r"[0-9a-f]{48}", value):
        raise SetupError("В .env.telegram-test нет пароля отдельной тестовой базы.")
    return value


def compose(*arguments: str, env: dict[str, str] | None = None) -> None:
    subprocess.run([*COMPOSE, *arguments], cwd=ROOT, env=env, check=True)


def check_tunnel_port() -> None:
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
            pass
    except OSError:
        return
    result = subprocess.run(
        [*COMPOSE, "port", "nginx", "80"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    if result.returncode or result.stdout.strip() != f"127.0.0.1:{PORT}":
        raise SetupError(f"Порт {PORT} занят другим приложением.")


def tunnel(values: dict[str, str]) -> None:
    check_tunnel_port()
    env = dict(os.environ)
    if token := values.get("NGROK_AUTHTOKEN"):
        env["NGROK_AUTHTOKEN"] = token
    subprocess.run(
        ["ngrok", "http", f"http://127.0.0.1:{PORT}", "--inspect=false"],
        cwd=ROOT,
        env=env,
        check=True,
    )


def start(values: dict[str, str]) -> None:
    token = test_token(values)
    user_id = required(values, "TELEGRAM_TEST_USER_ID")
    origin = required(values, "TELEGRAM_TEST_ORIGIN").rstrip("/")
    if not re.fullmatch(r"[0-9]{1,16}", user_id) or not 0 < int(user_id) < 2**52:
        raise SetupError("TELEGRAM_TEST_USER_ID должен содержать числовой ID вашего аккаунта.")
    if not re.fullmatch(
        r"https://[a-z0-9.-]+\.(?:ngrok-free\.(?:app|dev)|ngrok\.(?:app|dev|io))", origin
    ):
        raise SetupError("Укажите в TELEGRAM_TEST_ORIGIN адрес HTTPS от ngrok без пути.")
    check_tunnel_port()
    info = cast(dict[str, object], telegram(token, "getMe"))
    username = info.get("username")
    if not isinstance(username, str) or not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username):
        raise SetupError("Telegram не вернул имя тестового бота.")
    check_webhook(token)
    env = dict(
        os.environ,
        POSTGRES_PASSWORD=database_password(),
        TELEGRAM_TEST_BOT_TOKEN=token,
        TELEGRAM_TEST_BOT_USERNAME=username,
        TELEGRAM_TEST_USER_ID=user_id,
        TELEGRAM_TEST_ORIGIN=origin,
    )
    compose("config", "--quiet", env=env)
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
            payment = json_object(json_request(origin + "/api/payments/config"))
            if ready.get("database") == "connected" and payment.get("mode") == "mock":
                break
        except (OSError, ValueError):
            continue
    else:
        raise SetupError(
            "По адресу ngrok не найден тестовый стенд. Проверьте туннель и URL в .env."
        )
    compose("up", "-d", "--no-build", "--wait", "bot", env=env)
    print(f"Откройте https://t.me/{username} и отправьте /start.")
    print(f"Сайт тестового стенда: {origin}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Отдельный тестовый стенд Loventra")
    parser.add_argument("action", choices=("tunnel", "identify", "start", "logs", "stop"))
    action = str(parser.parse_args().action)
    values = configuration()
    try:
        if action == "tunnel":
            tunnel(values)
        elif action == "identify":
            identify(test_token(values))
        elif action == "start":
            start(values)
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
