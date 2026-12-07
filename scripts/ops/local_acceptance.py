"""Local release acceptance on a disposable Compose project (never on the main stack)."""

import argparse
import concurrent.futures
import json
import os
import secrets
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "svidanie-ci"
PORT = 18077
BASE = f"http://127.0.0.1:{PORT}"
COMPOSE = ["docker", "compose", "-f", "compose.yml", "--env-file", ".env.example", "-p", PROJECT]
SMOKES = (
    "privacy-retention",
    "privacy-rate",
    "privacy-concurrency",
    "provider-refund",
    "community",
    "paid-addons",
    "query-performance",
    "invitation-duplicate",
    "scheduled-delivery",
    "meeting-agreement",
    "meeting-reminder",
    "visual-presets",
    "promotions",
    "gift-certificates",
    "premium-publication",
    "payment-recovery",
    "scenario-customization",
)
ISOLATED = (
    ("7", "legal-documents"),
    ("8", "metrica"),
    ("9", "support"),
    ("10", "stars-foundation"),
    ("10", "stars-lifecycle"),
    ("11", "r11"),
    ("12", "admin-reset"),
    ("5", "merchant-vault"),
)


def run(
    args: list[str], env: dict[str, str], *, cwd: Path = ROOT, data: bytes | None = None
) -> None:
    print("RUN", " ".join(args), flush=True)
    subprocess.run(args, cwd=cwd, env=env, input=data, check=True)


def output(args: list[str], env: dict[str, str]) -> str:
    return subprocess.check_output(args, cwd=ROOT, env=env, text=True).strip()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def clean_environment() -> dict[str, str]:
    # Do not inherit application configuration or production credentials.
    names = {
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "TEMP",
        "TMP",
        "HOME",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "PROGRAMDATA",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "COMMONPROGRAMFILES",
        "COMMONPROGRAMFILES(X86)",
        "HOMEDRIVE",
        "HOMEPATH",
        "SYSTEMDRIVE",
        "LANG",
        "LC_ALL",
        "TERM",
        "NUMBER_OF_PROCESSORS",
    }
    return {key: value for key, value in os.environ.items() if key.upper() in names}


def verify_isolation(env: dict[str, str]) -> None:
    label = f"label=com.docker.compose.project={PROJECT}"
    for args in (
        ["docker", "ps", "-aq", "--filter", label],
        ["docker", "volume", "ls", "-q", "--filter", label],
        ["docker", "network", "ls", "-q", "--filter", label],
    ):
        require(not output(args, env), "Existing test resources: refusing to reuse or remove them")
    with socket.socket() as sock:
        require(sock.connect_ex(("127.0.0.1", PORT)) != 0, "Test port is occupied")
    config: dict[str, Any] = json.loads(output([*COMPOSE, "config", "--format", "json"], env))
    services = config["services"]
    require(config["name"] == PROJECT, "Wrong Compose project")
    require(
        all(
            v["name"].startswith(PROJECT + "_") and not v.get("external")
            for v in config["volumes"].values()
        ),
        "Non-isolated volume",
    )
    require(
        all(
            n["name"].startswith(PROJECT + "_") and not n.get("external")
            for n in config["networks"].values()
        ),
        "Non-isolated network",
    )
    ports = services["nginx"]["ports"]
    require(
        len(ports) == 1
        and ports[0]["published"] == str(PORT)
        and ports[0]["host_ip"] == "127.0.0.1",
        "Wrong HTTP port or bind address",
    )
    require(services["backend"]["image"] == "svidanie-ci-python:local", "Shared backend image")
    require(
        all(not s.get("ports") for name, s in services.items() if name != "nginx"),
        "Unexpected exposed port",
    )
    require(all(not s.get("network_mode") for s in services.values()), "Unexpected network mode")
    require(
        all(
            v.get("type") == "volume"
            for name in ("postgres", "backend")
            for v in services[name].get("volumes", [])
        ),
        "Unexpected database or media bind mount",
    )
    backend = services["backend"]["environment"]
    require(
        backend["PAYMENT_MODE"] == "mock"
        and backend["BOT_ENABLED"] == "false"
        and backend["TELEGRAM_BOT_TOKEN"] == "synthetic-test-token"
        and backend["TELEGRAM_STARS_ENABLED"] == "false",
        "Unsafe payment or bot configuration",
    )


def probe(path: str) -> float:
    start = time.perf_counter()
    with urlopen(BASE + path, timeout=10) as response:
        require(response.status == 200, "HTTP probe failed")
        response.read()
    return (time.perf_counter() - start) * 1000


def load_probe() -> None:
    paths = ["/api/ready", "/api/branding", "/", "/constructor"] * 25
    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        timings = list(pool.map(probe, paths))
    elapsed = time.perf_counter() - start
    p95 = sorted(timings)[94]
    print(
        f"LOAD_PASS requests=100 concurrency=8 errors=0 "
        f"p50_ms={statistics.median(timings):.1f} p95_ms={p95:.1f} "
        f"rps={100 / elapsed:.1f}",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--browser-only",
        action="store_true",
        help="Run isolated E2E, identity and expiry checks",
    )
    parser.add_argument(
        "--preflight", action="store_true", help="Validate isolation without starting containers"
    )
    parser.add_argument(
        "--smoke-only",
        choices=(*SMOKES, *(name for _, name in ISOLATED)),
        help="Run one database regression on the isolated project",
    )
    parser.add_argument(
        "--payments-only",
        action="store_true",
        help="Run isolated payment and financial lifecycle regressions",
    )
    args = parser.parse_args()
    env = clean_environment()
    env.update(
        COMPOSE_PROJECT_NAME=PROJECT,
        SVIDANIE_PYTHON_IMAGE="svidanie-ci-python:local",
        PHOTON_REVERSE_URL="disabled",
        HTTP_PORT=str(PORT),
        POSTGRES_PASSWORD=secrets.token_hex(24),
        POSTGRES_DB="svidanie",
        POSTGRES_USER="svidanie",
        BOT_ENABLED="false",
        TELEGRAM_AUTH_ENABLED="true",
        TELEGRAM_BOT_TOKEN="synthetic-test-token",
        TELEGRAM_BOT_USERNAME="synthetic_test_bot",
        PAYMENT_MODE="mock",
        PAYMENT_TEST_GUARD="isolated-ci-only",
        AUTH_ORIGINS=BASE,
        AUTH_COOKIE_SECURE="false",
        PAYMENT_RETURN_ORIGIN=BASE,
        TELEGRAM_STARS_ENABLED="false",
        TELEGRAM_STARS_REFUNDS_ENABLED="false",
        SITE_ORIGIN="",
        SITE_INDEX_PUBLIC="false",
        IDENTITY_TEST_PROJECT=PROJECT,
        E2E_BASE_URL=BASE,
        E2E_ADMIN_LOGIN="ci-admin",
        E2E_ADMIN_PASSWORD=secrets.token_hex(24),
    )
    if os.name == "nt":
        env["E2E_USE_SYSTEM_CHROME"] = "1"
    verify_isolation(env)
    print("ISOLATION_PREFLIGHT_PASS", flush=True)
    if args.preflight:
        return
    temp = tempfile.TemporaryDirectory(prefix="lovrenta-test-")
    reports = Path(temp.name)
    env["PLAYWRIGHT_JSON_OUTPUT_NAME"] = str(reports / "e2e.json")
    npm = "npm.cmd" if os.name == "nt" else "npm"

    def compose(*arguments: str, data: bytes | None = None) -> None:
        run([*COMPOSE, *arguments], env, data=data)

    def smoke(name: str, *options: str) -> None:
        print(f"SMOKE {name}", flush=True)
        compose(
            "exec",
            "-T",
            *options,
            "backend",
            "python",
            "-",
            data=(ROOT / "scripts" / "ci" / f"{name}-smoke.py").read_bytes(),
        )

    def isolated_checks(selected: tuple[tuple[str, str], ...]) -> None:
        for index, (stage, name) in enumerate(selected):
            db = f"lovrenta_r{stage}_test_local_{index}"
            compose("exec", "-T", "postgres", "createdb", "-U", "svidanie", db)
            try:
                options = (
                    "--rm",
                    "--no-deps",
                    "-T",
                    "-e",
                    f"POSTGRES_DB={db}",
                    "-e",
                    "AUTH_ORIGINS=http://test",
                )
                compose(
                    "run",
                    *options,
                    "--entrypoint",
                    "sh",
                    "backend",
                    "-c",
                    "alembic upgrade head && alembic check",
                )
                compose(
                    "run",
                    *options,
                    "--entrypoint",
                    "python",
                    "backend",
                    "-",
                    data=(ROOT / "scripts" / "ci" / f"{name}-smoke.py").read_bytes(),
                )
            finally:
                compose("exec", "-T", "postgres", "dropdb", "-U", "svidanie", db)

    try:
        if args.smoke_only or args.payments_only:
            compose("up", "-d", "--build", "--wait", "--wait-timeout", "180", "postgres", "backend")
            compose("exec", "-T", "backend", "alembic", "check")
            if args.payments_only:
                for name in (
                    "provider-refund",
                    "paid-addons",
                    "promotions",
                    "gift-certificates",
                    "premium-publication",
                    "payment-recovery",
                    "privacy-concurrency",
                ):
                    smoke(name)
                isolated_checks(
                    tuple(
                        item
                        for item in ISOLATED
                        if item[1] in ("stars-foundation", "stars-lifecycle", "merchant-vault")
                    )
                )
                print("PAYMENT_ACCEPTANCE_PASS", flush=True)
            else:
                selected = tuple(item for item in ISOLATED if item[1] == args.smoke_only)
                if selected:
                    isolated_checks(selected)
                else:
                    smoke(args.smoke_only)
            return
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
        )
        compose("exec", "-T", "backend", "alembic", "check")
        compose(
            "exec",
            "-T",
            "backend",
            "python",
            "-m",
            "app.auth.bootstrap",
            env["E2E_ADMIN_LOGIN"],
            "--password-stdin",
            data=(env["E2E_ADMIN_PASSWORD"] + "\n").encode(),
        )
        run([sys.executable, "scripts/ci/identity-smoke.py"], env)
        run(
            [npm, "run", "test:e2e", "--", "--workers=1", "--reporter=line,json"],
            env,
            cwd=ROOT / "apps" / "frontend",
        )
        run([sys.executable, "scripts/ci/invitation-expiry-smoke.py"], env)
        env["GEOAPIFY_PUBLIC_KEY"] = "synthetic-geocoder-fixture"
        env["E2E_GEOAPIFY_MOCK"] = "1"
        compose("up", "-d", "--no-deps", "--no-build", "--wait", "frontend")
        compose("exec", "-T", "nginx", "nginx", "-s", "reload")
        env["PLAYWRIGHT_JSON_OUTPUT_NAME"] = str(reports / "geocoder.json")
        run(
            [
                npm,
                "run",
                "test:e2e",
                "--",
                "location-picker.spec.ts",
                "--workers=1",
                "--reporter=line,json",
            ],
            env,
            cwd=ROOT / "apps" / "frontend",
        )
        run(
            [
                sys.executable,
                "scripts/ci/check-e2e.py",
                str(reports / "e2e.json"),
                str(reports / "geocoder.json"),
            ],
            env,
        )
        env.pop("GEOAPIFY_PUBLIC_KEY")
        env.pop("E2E_GEOAPIFY_MOCK")
        if args.browser_only:
            print("BROWSER_CHECKS_PASS", flush=True)
            return
        for name in SMOKES:
            smoke(name)
        isolated_checks(ISOLATED)
        # Public SEO runs against an isolated frontend with a reserved domain.
        env["SITE_ORIGIN"] = "https://lovrenta.example"
        env["SITE_INDEX_PUBLIC"] = "true"
        env["E2E_SITE_ORIGIN"] = env["SITE_ORIGIN"]
        env["E2E_INDEX_PUBLIC"] = "true"
        compose("up", "-d", "--no-deps", "--no-build", "--wait", "frontend")
        compose("exec", "-T", "nginx", "nginx", "-s", "reload")
        env["PLAYWRIGHT_JSON_OUTPUT_NAME"] = str(reports / "seo.json")
        run(
            [
                npm,
                "run",
                "test:e2e",
                "--",
                "seo.spec.ts",
                "--workers=1",
                "--reporter=line,json",
            ],
            env,
            cwd=ROOT / "apps" / "frontend",
        )
        load_probe()
        compose(
            "exec",
            "-T",
            "-e",
            "BACKUP_DRILL_FIXTURE=1",
            "backend",
            "python",
            "-",
            data=(ROOT / "scripts/ci/backup-fixture.py").read_bytes(),
        )
        compose("stop", "backend")
        run(
            [
                sys.executable,
                "scripts/ops/backup.py",
                "create",
                "--project",
                PROJECT,
                "--destination",
                str(reports / "backup"),
            ],
            env,
        )
        backups = list((reports / "backup").glob(PROJECT + "-*"))
        require(len(backups) == 1, "Expected one complete backup")
        run(
            [
                sys.executable,
                "scripts/ops/restore_drill.py",
                str(backups[0]),
                "--backend-image",
                "svidanie-ci-python:local",
                "--upgrade",
            ],
            env,
        )
        compose("up", "-d", "--no-build", "--wait", "backend")
        compose("exec", "-T", "nginx", "nginx", "-s", "reload")
        smoke("privacy-quota")
        print("LOCAL_ACCEPTANCE_PASS", flush=True)
    finally:
        # Project was verified absent before startup. Never remove other projects.
        try:
            compose("down", "-v", "--remove-orphans")
        finally:
            temp.cleanup()


if __name__ == "__main__":
    main()
