"""One-shot health, certificate and backup freshness checks for external monitoring."""

import argparse
import json
import socket
import ssl
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen


class MonitorArgs(argparse.Namespace):
    origin: str
    ca_file: str | None
    local_http: bool
    min_cert_days: float
    backup_dir: Path | None
    project: str
    max_backup_hours: float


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
    result: dict[str, bool | float] = {}
    for path in ("/healthz", "/api/health", "/api/ready"):
        try:
            with urlopen(args.origin + path, timeout=5, context=context) as response:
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
                data = json.loads(path.read_text(encoding="utf-8"))
                if data["project"] == args.project:
                    manifests.append(
                        datetime.strptime(data["created_at"], "%Y%m%dT%H%M%S%fZ").replace(
                            tzinfo=UTC
                        )
                    )
            hours = (datetime.now(UTC) - max(manifests)).total_seconds() / 3600
            result["backup_age_hours"] = round(hours, 2)
            result["backup_ok"] = 0 <= hours <= args.max_backup_hours
        except Exception:
            result["backup_ok"] = False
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
    args = parser.parse_args(namespace=MonitorArgs())
    sys.exit(0 if check(args) else 1)
