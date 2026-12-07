"""Local process heartbeats for container health checks; never expose secrets."""

import os
import sys
import time
from pathlib import Path
from urllib.request import urlopen

# The containers are single-process and each has its own writable /tmp.
ROOT = Path("/tmp/lovrenta-health")
BACKEND = {"media": 900, "retention": 900, "payments": 180, "receipts": 90}
BOT = {"polling": 120, "notifications": 90, "outbox": 90, "stars_history": 900}


def reset(names: dict[str, int]) -> None:
    ROOT.mkdir(mode=0o700, exist_ok=True)
    for name in names:
        (ROOT / name).unlink(missing_ok=True)


def pulse(name: str) -> None:
    ROOT.mkdir(mode=0o700, exist_ok=True)
    temporary = ROOT / (name + ".tmp")
    temporary.write_text(str(time.monotonic()), encoding="ascii")
    temporary.replace(ROOT / name)


def fresh(name: str, max_age: int) -> bool:
    try:
        age = time.monotonic() - float((ROOT / name).read_text(encoding="ascii"))
        return 0 <= age <= max_age
    except (OSError, ValueError):
        return False


def set_bot_health_mode(mode: str) -> None:
    ROOT.mkdir(mode=0o700, exist_ok=True)
    temporary = ROOT / "bot-mode.tmp"
    temporary.write_text(mode, encoding="ascii")
    temporary.replace(ROOT / "bot-mode")


def check(service: str) -> bool:
    if service == "backend":
        try:
            with urlopen("http://127.0.0.1:8000/api/ready", timeout=3) as response:
                if response.status != 200:
                    return False
        except OSError:
            return False
        names = BACKEND
    elif service == "bot":
        if os.getenv("DEPLOYMENT_MODE") == "production":
            try:
                mode = (ROOT / "bot-mode").read_text(encoding="ascii")
            except OSError:
                return False
            if mode not in ("setup", "active"):
                return False
            names = BOT if mode == "active" else {"setup": 90}
        else:
            names = BOT if os.getenv("BOT_ENABLED", "false").lower() == "true" else {"disabled": 90}
    else:
        return False
    stale = [name for name, age in names.items() if not fresh(name, age)]
    if stale:
        print("Stale workers: " + ", ".join(stale))
    return not stale


if __name__ == "__main__":
    sys.exit(0 if len(sys.argv) == 2 and check(sys.argv[1]) else 1)
