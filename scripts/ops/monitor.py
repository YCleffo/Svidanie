"""One-shot health, certificate and backup freshness checks for external monitoring."""

import argparse
import json
import shutil
import socket
import ssl
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

from backup import FILES, digest


class MonitorArgs(argparse.Namespace):
    origin: str
    ca_file: str | None
    local_http: bool
    min_cert_days: float
    backup_dir: Path | None
    project: str
    max_backup_hours: float
    verify_backup: bool
    docker_health: bool
    disk_path: list[Path]
    min_free_gib: float
    deployment_state: Path | None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> None:
        return None


def backup_timestamp(folder: Path, project: str, full: bool) -> datetime:
    data = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if data["project"] != project or data["format"] != 1 or set(data["files"]) != set(FILES):
        raise ValueError("Invalid backup manifest")
    created = datetime.strptime(data["created_at"], "%Y%m%dT%H%M%S%fZ").replace(tzinfo=UTC)
    for name in FILES:
        file = folder / name
        entry = data["files"][name]
        if not file.is_file() or file.stat().st_size != entry["bytes"] or entry["bytes"] <= 0:
            raise ValueError("Backup file missing or truncated")
        if full and digest(file) != entry["sha256"]:
            raise ValueError("Backup checksum mismatch")
    return created


def docker_services(project: str) -> dict[str, bool]:
    import subprocess

    expected = ("postgres", "backend", "bot", "frontend", "nginx")
    result: dict[str, bool] = {}
    for service in expected:
        try:
            ids = subprocess.check_output(
                [
                    "docker",
                    "ps",
                    "-aq",
                    "--filter",
                    f"label=com.docker.compose.project={project}",
                    "--filter",
                    f"label=com.docker.compose.service={service}",
                ],
                text=True,
                timeout=10,
            ).split()
            if len(ids) != 1:
                result["docker_" + service] = False
                continue
            state = json.loads(
                subprocess.check_output(
                    ["docker", "inspect", "--format", "{{json .State}}", ids[0]], timeout=10
                )
            )
            result["docker_" + service] = bool(
                state.get("Running") and state.get("Health", {}).get("Status") == "healthy"
            )
        except Exception:
            result["docker_" + service] = False
    return result


def check(args: MonitorArgs) -> bool:
    parsed = urlsplit(args.origin)
    if parsed.scheme != "https" and not (
        args.local_http
        and parsed.scheme == "http"
        and parsed.hostname in ("localhost", "127.0.0.1")
    ):
        raise ValueError("HTTPS origin required")
    if (
        not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Canonical origin required")
    context = ssl.create_default_context(cafile=args.ca_file)
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context), NoRedirect())
    result: dict[str, bool | float] = {}
    for path in ("/healthz", "/api/health", "/api/ready"):
        try:
            with opener.open(args.origin + path, timeout=5) as response:
                data = json.load(response)
                result[path] = response.status == 200 and data.get("status") == "ok"
                if path == "/api/ready":
                    result[path] = result[path] and data.get("database") == "connected"
        except Exception:
            result[path] = False
    if parsed.scheme == "https":
        try:
            with socket.create_connection((parsed.hostname, parsed.port or 443), timeout=5) as raw:
                with context.wrap_socket(raw, server_hostname=parsed.hostname) as tls:
                    certificate = tls.getpeercert()
                    if not certificate:
                        raise ValueError("Missing peer certificate")
                    not_after = certificate.get("notAfter")
                    if not isinstance(not_after, str):
                        raise ValueError("Missing certificate expiration")
                    expires = ssl.cert_time_to_seconds(not_after)
            days = (expires - datetime.now(UTC).timestamp()) / 86400
            result["certificate_days"] = round(days, 2)
            result["certificate_ok"] = days >= args.min_cert_days
        except Exception:
            result["certificate_ok"] = False
    if args.backup_dir:
        try:
            manifests: list[datetime] = []
            backup_dir = args.backup_dir
            for path in backup_dir.glob(args.project + "-*/manifest.json"):
                if path.parent.name.endswith(".incomplete"):
                    continue
                manifests.append(backup_timestamp(path.parent, args.project, args.verify_backup))
            hours = (datetime.now(UTC) - max(manifests)).total_seconds() / 3600
            result["backup_age_hours"] = round(hours, 2)
            result["backup_ok"] = 0 <= hours <= args.max_backup_hours
        except Exception:
            result["backup_ok"] = False
    if args.docker_health:
        result.update(docker_services(args.project))
    for path in args.disk_path:
        try:
            free = shutil.disk_usage(path).free / 1024**3
            result[f"free_gib:{path}"] = round(free, 2)
            result[f"disk_ok:{path}"] = free >= args.min_free_gib
        except OSError:
            result[f"disk_ok:{path}"] = False
    if args.deployment_state:
        try:
            state = json.loads(args.deployment_state.read_text(encoding="utf-8"))
            status = state.get("status")
            result["deployment_ok"] = status == "confirmed"
            if status == "pending":
                age = datetime.now(UTC) - datetime.fromisoformat(state["updated_at"])
                result["pending_release_minutes"] = round(age.total_seconds() / 60, 2)
                result["deployment_ok"] = 0 <= age.total_seconds() <= 3600
        except (OSError, ValueError, KeyError, TypeError):
            result["deployment_ok"] = False
    print(json.dumps(result, sort_keys=True))
    return all(value for value in result.values() if isinstance(value, bool))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--ca-file")
    parser.add_argument("--local-http", action="store_true")
    parser.add_argument("--min-cert-days", type=float, default=14)
    parser.add_argument("--backup-dir", type=Path)
    parser.add_argument("--project", default="svidanie")
    parser.add_argument("--max-backup-hours", type=float, default=26)
    parser.add_argument(
        "--verify-backup", action="store_true", help="Hash backup files (potentially expensive)"
    )
    parser.add_argument(
        "--docker-health", action="store_true", help="Check all five local Compose services"
    )
    parser.add_argument("--disk-path", action="append", default=[], type=Path)
    parser.add_argument("--min-free-gib", type=float, default=5)
    parser.add_argument("--deployment-state", type=Path)
    args = parser.parse_args(namespace=MonitorArgs())
    sys.exit(0 if check(args) else 1)
