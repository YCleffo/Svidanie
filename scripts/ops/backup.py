"""Consistent offline database + media backup. Never stops services automatically."""

import argparse
import hashlib
import json
import os
import re
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import NotRequired, TypedDict, cast

ROOT = Path(__file__).resolve().parents[2]
FILES = ("database.dump", "media.tar.gz")


class FileEntry(TypedDict):
    bytes: int
    sha256: str


class Fingerprint(TypedDict):
    rows: int
    sha256: str


class Manifest(TypedDict):
    format: int
    project: str
    created_at: str
    database: NotRequired[dict[str, Fingerprint]]
    files: dict[str, FileEntry]


class ContainerConfig(TypedDict):
    Labels: dict[str, str]


class ContainerState(TypedDict):
    Running: bool
    Restarting: bool
    Status: str


class Mount(TypedDict):
    Destination: str
    Type: str
    Name: NotRequired[str]


class Container(TypedDict):
    Id: str
    Image: str
    Config: ContainerConfig
    State: ContainerState
    Mounts: list[Mount]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


CRITICAL_TABLES: tuple[str, ...] = (
    "accounts",
    "payment_provider_credentials",
    "installation_state",
    "invitation_attachments",
    "scheduled_deliveries",
    "meeting_reminders",
    "visual_presets",
    "platform_branding",
    "creators",
    "invitations",
    "media_assets",
    "promotions",
    "payment_orders",
    "gift_certificates",
    "payment_tariffs",
    "finance_events",
    "refund_operations",
    "customer_reviews",
    "partners",
    "partner_referrals",
    "legal_revisions",
    "metrica_integration",
    "support_tickets",
    "support_messages",
    "support_attachments",
    "stars_tariffs",
    "stars_payments",
    "stars_receipts",
    "telegram_notifications",
)


def ordering_key(table: str) -> str:
    return {
        "payment_provider_credentials": "mode",
        "invitation_attachments": "invitation_id, position",
        "scheduled_deliveries": "invitation_id",
        "meeting_reminders": "invitation_id",
        "visual_presets": "creator_id, id",
        "promotions": "code",
        "gift_certificates": "order_id",
        "partner_referrals": "creator_id",
        "stars_tariffs": "product",
        "stars_payments": "order_id",
    }.get(table, "id")


def database_fingerprints(command: Callable[[str], list[str]]) -> dict[str, Fingerprint]:
    """Hash deterministic rows without retaining or printing personal data."""
    result: dict[str, Fingerprint] = {}
    for table in CRITICAL_TABLES:
        exists = subprocess.check_output(
            command(f"SELECT to_regclass('public.{table}') IS NOT NULL")
        ).strip()
        if exists == b"f":
            continue
        if exists != b"t":
            raise SystemExit("Could not inspect database table")
        key = ordering_key(table)
        sql = (
            f"COPY (SELECT row_to_json(t)::text FROM public.{table} AS t ORDER BY {key}) TO STDOUT"
        )
        count = 0
        digest = hashlib.sha256()
        with subprocess.Popen(command(sql), stdout=subprocess.PIPE) as process:
            if process.stdout is None:
                raise SystemExit("Database fingerprint stream unavailable")
            for line in process.stdout:
                digest.update(line)
                count += 1
            if process.wait() != 0:
                raise SystemExit("Database fingerprint failed")
        result[table] = {"rows": count, "sha256": digest.hexdigest()}
    return result


def verify(folder: Path) -> Manifest:
    manifest = cast(Manifest, json.loads((folder / "manifest.json").read_text(encoding="utf-8")))
    if manifest.get("format") != 1 or set(manifest["files"]) != set(FILES):
        raise SystemExit("Invalid backup manifest")
    for name in FILES:
        path = folder / name
        entry = manifest["files"][name]
        if path.stat().st_size != entry["bytes"] or digest(path) != entry["sha256"]:
            raise SystemExit("Backup integrity check failed: " + name)
    print("BACKUP_VERIFY_PASS")
    return manifest


def backup(project: str, destination: Path, media_image: str | None = None) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project):
        raise SystemExit("Explicit valid Compose project required")
    output = destination.resolve()
    if output.is_relative_to(ROOT):
        raise SystemExit("Store backups outside the source repository")

    def containers(service: str) -> list[Container]:
        ids = subprocess.check_output(
            [
                "docker",
                "ps",
                "-a",
                "-q",
                "--filter",
                f"label=com.docker.compose.project={project}",
                "--filter",
                f"label=com.docker.compose.service={service}",
            ],
            text=True,
        ).split()
        states = (
            cast(list[Container], json.loads(subprocess.check_output(["docker", "inspect", *ids])))
            if ids
            else []
        )
        for container in states:
            labels = container["Config"]["Labels"]
            if (
                labels.get("com.docker.compose.project") != project
                or labels.get("com.docker.compose.service") != service
            ):
                raise SystemExit("Container project or service mismatch")
        return states

    def single(service: str) -> Container:
        states = containers(service)
        if len(states) != 1:
            raise SystemExit(f"Exactly one existing {service} container required")
        return states[0]

    def check_quiescent() -> None:
        for service in ("backend", "bot"):
            for container in containers(service):
                state = container["State"]
                if (
                    state["Running"]
                    or state["Restarting"]
                    or state["Status"] not in {"exited", "created", "dead"}
                ):
                    raise SystemExit("Stop backend and bot first; no writers may run during backup")

    def capture(path: Path, *command: str) -> None:
        with path.open("xb") as stream:
            subprocess.run(list(command), check=True, cwd=ROOT, stdout=stream)

    check_quiescent()
    state = single("backend")
    postgres = single("postgres")
    if not postgres["State"]["Running"]:
        raise SystemExit("PostgreSQL must be running")
    postgres_id = postgres["Id"]
    mounts = [
        m
        for m in state["Mounts"]
        if m["Destination"] == "/var/lib/platform-media" and m["Type"] == "volume"
    ]
    if len(mounts) != 1:
        raise SystemExit("Expected one existing named media volume")
    volume = mounts[0].get("Name")
    if not volume:
        raise SystemExit("Expected a named media volume")
    media_image = media_image or state["Image"]
    subprocess.run(
        ["docker", "image", "inspect", media_image], check=True, stdout=subprocess.DEVNULL
    )
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    folder = output / (project + "-" + stamp + ".incomplete")
    folder.mkdir(mode=0o700)
    capture(
        folder / "database.dump",
        "docker",
        "exec",
        postgres_id,
        "sh",
        "-ec",
        'exec pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"',
    )
    capture(
        folder / "media.tar.gz",
        "docker",
        "run",
        "--rm",
        "--pull",
        "never",
        "--network",
        "none",
        "--read-only",
        "--mount",
        f"type=volume,src={volume},dst=/media,readonly",
        "--entrypoint",
        "tar",
        media_image,
        "-C",
        "/media",
        "-czf",
        "-",
        ".",
    )

    def psql_command(sql: str) -> list[str]:
        return [
            "docker",
            "exec",
            postgres_id,
            "sh",
            "-ec",
            'exec psql -X -At -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "$1"',
            "sh",
            sql,
        ]

    fingerprints = database_fingerprints(psql_command)
    check_quiescent()
    if any((folder / name).stat().st_size == 0 for name in FILES):
        raise SystemExit("Empty backup artifact")
    manifest: Manifest = {
        "format": 1,
        "project": project,
        "created_at": stamp,
        "database": fingerprints,
        "files": {
            name: {"bytes": (folder / name).stat().st_size, "sha256": digest(folder / name)}
            for name in FILES
        },
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    verify(folder)
    complete = folder.with_suffix("")
    os.rename(folder, complete)
    print("BACKUP_COMPLETE", complete)
    return complete


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--project", required=True)
    create.add_argument("--destination", required=True, type=Path)
    create.add_argument(
        "--media-image",
        help="Existing trusted image containing tar, matching media volume permissions",
    )
    validate = sub.add_parser("verify")
    validate.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.command == "create":
        backup(args.project, args.destination, args.media_image)
    else:
        verify(args.folder)


if __name__ == "__main__":
    main()
