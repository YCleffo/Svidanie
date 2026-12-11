"""Root-owned Lovrenta release transaction. SSH may only submit or poll a release."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from backup import backup, verify

STATE = Path("/var/lib/lovrenta-deploy")
CONFIG = Path("/srv/lovrenta")
BACKUPS = Path("/srv/backups/lovrenta")
PROJECT = "lovrenta"
ORIGIN = "https://lovrenta.ru"
REGISTRY = "ghcr.io/ycleffo/svidanie"
MIGRATION = "lovrenta-release-migration"
APP = ("backend", "bot", "frontend", "nginx")
IMAGE_KEYS = ("SVIDANIE_PYTHON_IMAGE", "SVIDANIE_FRONTEND_IMAGE", "SVIDANIE_NGINX_IMAGE")
PACKAGES = ("python", "frontend", "nginx")
GIB = 1024**3


class Release(TypedDict):
    sha: str
    run: int
    attempt: int
    digests: list[str]


class Journal(TypedDict):
    current: Release | None
    pending: Release | None
    last: Release | None
    status: str
    phase: str
    updated_at: NotRequired[str]


def command(*args: str) -> str:
    return subprocess.check_output(args, text=True).strip()


def run(*args: str, env: dict[str, str] | None = None) -> None:
    subprocess.run(args, check=True, env=env)


def atomic(path: Path, content: str) -> None:
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    temporary.replace(path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def journal() -> Journal:
    try:
        return cast(Journal, json.loads((STATE / "journal.json").read_text(encoding="utf-8")))
    except FileNotFoundError:
        return {"current": None, "pending": None, "last": None, "status": "", "phase": ""}


def save(state: Journal) -> None:
    state["updated_at"] = datetime.now(UTC).isoformat()
    atomic(STATE / "journal.json", json.dumps(state) + "\n")


def revision(release: Release) -> tuple[int, int]:
    return release["run"], release["attempt"]


def parse(fields: list[str]) -> Release:
    if len(fields) != 6:
        raise ValueError("Expected SHA, run, attempt and three digests")
    sha, number, attempt, *digests = fields
    if (
        not re.fullmatch(r"[a-f0-9]{40}", sha)
        or not all(re.fullmatch(r"[1-9][0-9]{0,8}", item) for item in (number, attempt))
        or not all(re.fullmatch(r"sha256:[a-f0-9]{64}", digest) for digest in digests)
    ):
        raise ValueError("Invalid release metadata")
    return {"sha": sha, "run": int(number), "attempt": int(attempt), "digests": digests}


def release_dir(release: Release) -> Path:
    number, attempt = revision(release)
    return STATE / "releases" / f"{number}.{attempt}"


@contextmanager
def locked(*, wait: bool = False) -> Generator[None]:
    if sys.platform == "win32":
        raise RuntimeError("The deployment worker runs on the Linux Docker host")
    else:
        import fcntl

        with (STATE / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            yield


def images(release: Release) -> tuple[str, ...]:
    return tuple(
        f"{REGISTRY}-{package}@{digest}"
        for package, digest in zip(PACKAGES, release["digests"], strict=True)
    )


def compose_args(release: Release) -> tuple[list[str], dict[str, str]]:
    folder = release_dir(release)
    args = [
        "docker",
        "compose",
        "-p",
        PROJECT,
        "--env-file",
        str(CONFIG / "production.env"),
        "-f",
        str(folder / "compose.yml"),
        "-f",
        str(folder / "compose.production.yml"),
    ]
    env = {"PATH": os.defpath + ":/usr/local/bin", "HOME": "/root", "COMPOSE_DISABLE_ENV_FILE": "1"}
    env.update(zip(IMAGE_KEYS, images(release), strict=True))
    return args, env


def compose(release: Release, *args: str) -> None:
    base, env = compose_args(release)
    run(*base, *args, env=env)


def stop(release: Release, *services: str) -> None:
    compose(release, "stop", "--timeout", "45", *services)


def start(release: Release, *services: str) -> None:
    compose(
        release,
        "up",
        "-d",
        "--no-deps",
        "--no-build",
        "--pull",
        "never",
        "--wait",
        "--wait-timeout",
        "240",
        *services,
    )


def ensure_image(image: str) -> None:
    if subprocess.run(
        ["docker", "image", "inspect", image], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode:
        run("docker", "pull", image)


def docker_containers(service: str = "") -> list[str]:
    args = ["docker", "ps", "-aq", "--filter", f"label=com.docker.compose.project={PROJECT}"]
    if service:
        args += ["--filter", f"label=com.docker.compose.service={service}"]
    return command(*args).split()


def postgres(release: Release, *, first: bool) -> None:
    base, env = compose_args(release)
    cfg = json.loads(subprocess.check_output([*base, "config", "--format", "json"], env=env))
    expected = str(cfg["services"]["postgres"]["image"])
    if not re.fullmatch(r"postgres:18-alpine@sha256:[0-9a-f]{64}", expected):
        raise RuntimeError("Unexpected PostgreSQL image")
    ids = docker_containers("postgres")
    if (
        len(ids) == 1
        and command("docker", "inspect", "-f", "{{.Config.Image}}", ids[0]) != expected
    ):
        raise RuntimeError("PostgreSQL image changes require a separate maintenance operation")
    if (not ids and not first) or len(ids) > 1:
        raise RuntimeError("Missing or ambiguous PostgreSQL container")
    ensure_image(expected)
    if first:
        start(release, "postgres")
        return
    for _ in range(15):
        if command("docker", "inspect", "-f", "{{.State.Health.Status}}", ids[0]) == "healthy":
            return
        time.sleep(2)
    else:
        raise RuntimeError("PostgreSQL is not healthy")


def free_space(*, snapshot: bool) -> None:
    docker_root = Path(command("docker", "info", "-f", "{{.DockerRootDir}}"))
    for path in (STATE, BACKUPS, docker_root):
        if shutil.disk_usage(path).free < 5 * GIB:
            raise RuntimeError(f"Less than 5 GiB free on filesystem for {path}")
    if snapshot:
        total = 0
        for name in ("postgres_data", "media_data"):
            mount = command(
                "docker", "volume", "inspect", "-f", "{{.Mountpoint}}", f"{PROJECT}_{name}"
            )
            total += int(command("du", "-sb", "--", mount).split()[0])
        if shutil.disk_usage(BACKUPS).free < total + GIB:
            raise RuntimeError("Insufficient space for PostgreSQL and media snapshot")


def prepare(release: Release) -> None:
    folder = release_dir(release)
    folder.mkdir(parents=True, exist_ok=True)
    python, _, proxy = images(release)
    for image in images(release):
        ensure_image(image)
        label = '{{index .Config.Labels "org.opencontainers.image.revision"}}'
        if command("docker", "image", "inspect", "-f", label, image) != release["sha"]:
            raise RuntimeError("Image revision does not match the checked commit")
    container = command("docker", "create", proxy)
    try:
        for name in ("compose.yml", "compose.production.yml"):
            run(
                "docker",
                "cp",
                f"{container}:/usr/share/lovrenta/release/{name}",
                str(folder / name),
            )
    finally:
        run("docker", "rm", container)
    migration_hash = command(
        "docker",
        "run",
        "--rm",
        "--pull",
        "never",
        "--network",
        "none",
        "--read-only",
        "--entrypoint",
        "python",
        python,
        "-c",
        "import hashlib; from pathlib import Path; files=sorted(Path('/app/migrations').rglob('*.py'));"
        " assert files; print(hashlib.sha256(b''.join(str(p).encode()+b'\\0'+ "
        "hashlib.sha256(p.read_bytes()).digest() for p in files)).hexdigest())",
    )
    atomic(folder / "migrations", migration_hash + "\n")
    run("sync", "-f", str(folder))
    compose(release, "config", "--quiet")
    run("nginx", "-t", "-q")
    compose(
        release,
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "--pull",
        "never",
        "--entrypoint",
        "python",
        "backend",
        "-m",
        "app.core.preflight",
    )


def migrate(release: Release) -> None:
    existing = command(
        "docker",
        "ps",
        "-aq",
        "--filter",
        f"name=^/{MIGRATION}$",
        "--filter",
        f"label=com.docker.compose.project={PROJECT}",
        "--filter",
        "label=com.docker.compose.oneoff=True",
    )
    if existing:
        if command("docker", "inspect", "-f", "{{.State.Status}}", existing) not in {
            "exited",
            "dead",
        }:
            raise RuntimeError("Previous migration container has not exited")
        run("docker", "rm", existing)
    compose(
        release,
        "run",
        "--name",
        MIGRATION,
        "--rm",
        "--no-deps",
        "-T",
        "--pull",
        "never",
        "--entrypoint",
        "sh",
        "backend",
        "-ec",
        "alembic upgrade head && alembic check",
    )


def probe() -> None:
    run(
        sys.executable,
        str(Path(__file__).with_name("monitor.py")),
        ORIGIN,
        "--project",
        PROJECT,
        "--docker-health",
        "--min-cert-days",
        "1",
    )


def try_restore(old: Release | None, candidate: Release, phase: str) -> bool:
    if phase == "prepare":
        # No running service was stopped or replaced.
        return True
    if phase == "migration" and old is not None:
        stop(candidate, *APP)
        if (release_dir(old) / "migrations").read_bytes() != (
            release_dir(candidate) / "migrations"
        ).read_bytes():
            return False
        compose(
            old,
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--pull",
            "never",
            "--entrypoint",
            "alembic",
            "backend",
            "check",
        )
    if old is None:
        if phase == "migration":
            stop(candidate, *APP)
        return False
    start(old, *APP)
    probe()
    return True


def deploy(state: Journal, release: Release) -> None:
    old = state["current"]
    try:
        if state["phase"] == "prepare":
            free_space(snapshot=False)
            prepare(release)
            postgres(release, first=old is None)
            free_space(snapshot=old is not None)
            state["phase"] = "snapshot"
            save(state)
        if state["phase"] == "snapshot":
            if old:
                # Stop polling/workers and API before copying PostgreSQL and media.
                stop(old, "bot", "backend")
                verify(backup(PROJECT, BACKUPS))
                run("sync", "-f", str(BACKUPS))
            state["phase"] = "migration"
            save(state)
        stop(release, "bot", "backend")
        postgres(release, first=old is None)
        migrate(release)
        start(release, *APP)
        probe()
    except (Exception, SystemExit) as exc:
        print(f"Release failed ({state['phase']}): {exc}", file=sys.stderr, flush=True)
        restored = False
        try:
            restored = try_restore(old, release, state["phase"])
        except (Exception, SystemExit) as recovery:
            print(f"Automatic recovery failed: {recovery}", file=sys.stderr, flush=True)
        state.update(pending=None, status="failed" if restored else "blocked")
        save(state)
        raise SystemExit(1) from None
    state.update(current=release, pending=None, status="confirmed", phase="")
    save(state)


def status(release: Release, state: Journal) -> str:
    if state["pending"] == release:
        return "pending"
    if state["last"] == release:
        return state["status"]
    if state["current"] == release:
        return "confirmed"
    return "unknown"


def submit(release: Release, *, bootstrap: bool, manual: bool = False) -> None:
    with locked():
        state = journal()
        last = state["last"]
        if status(release, state) != "unknown":
            print(status(release, state), flush=True)
        else:
            if state["pending"] or state["status"] == "blocked":
                raise RuntimeError("An active or blocked release requires operator attention")
            if last and revision(release) <= revision(last):
                raise RuntimeError("Outdated release")
            if bootstrap:
                if state["current"] or (
                    not last
                    and (
                        docker_containers()
                        or command(
                            "docker",
                            "volume",
                            "ls",
                            "-q",
                            "--filter",
                            f"label=com.docker.compose.project={PROJECT}",
                        )
                    )
                ):
                    raise RuntimeError("Bootstrap requires a new production installation")
            elif manual and not state["current"]:
                raise RuntimeError("Manual update requires a confirmed production release")
            elif not manual and not (state["current"] and (CONFIG / "cd-ready").is_file()):
                raise RuntimeError("Production CD is disabled on this server")
            state.update(last=release, pending=release, status="pending", phase="prepare")
            save(state)
            print("pending", flush=True)
    if status(release, journal()) == "pending":
        run("systemctl", "start", "--no-block", "lovrenta-deploy.service")


def main(args: list[str]) -> None:
    if args == ["worker"]:
        with locked(wait=True):
            state = journal()
            if (release := state["pending"]) is not None:
                deploy(state, release)
    elif args == ["request"]:
        # The forced SSH command never evaluates SSH_ORIGINAL_COMMAND.
        verb, *fields = sys.stdin.readline(300).split()
        release = parse(fields)
        if verb == "status":
            print(status(release, journal()))
        elif verb == "deploy":
            submit(release, bootstrap=False)
        else:
            raise ValueError("Invalid release operation")
    elif args[:1] == ["bootstrap"]:
        submit(parse(args[1:]), bootstrap=True)
    elif args[:1] == ["update"]:
        # This subcommand is for a privileged local operator only. The SSH
        # forced command below sudo can run only the fixed request subcommand.
        submit(parse(args[1:]), bootstrap=False, manual=True)
    elif args == ["status"]:
        print(json.dumps(journal(), indent=2))
    elif args == ["resume"]:
        with locked():
            state = journal()
            if state["status"] != "blocked" or not state["last"]:
                raise RuntimeError("No blocked release to resume")
            state.update(pending=state["last"], status="pending")
            save(state)
        run("systemctl", "start", "--no-block", "lovrenta-deploy.service")
    else:
        raise ValueError("Expected worker, request, bootstrap, update, status or resume")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main(sys.argv[1:])
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
