"""Restore a verified backup into NEW disposable Docker resources, never the live DB."""

import argparse
import hashlib
import json
import os
import subprocess
import tarfile
import time
from collections.abc import Mapping
from pathlib import Path
from typing import BinaryIO, cast
from uuid import UUID, uuid4

from backup import CRITICAL_TABLES, database_fingerprints, ordering_key, verify

BRAND_UPGRADE_COLUMNS = {
    "name": "CASE WHEN name IS NULL OR lower(name) = 'loventra' THEN 'Lovrenta' ELSE name END",
    "seo_title": "coalesce(regexp_replace(seo_title, 'loventra', 'Lovrenta', 'gi'), 'Lovrenta')",
    "description": "regexp_replace(description, 'loventra', 'Lovrenta', 'gi')",
    "logo_url": "CASE WHEN logo_url IS NULL OR logo_url = '/brand/loventra.svg' THEN '/brand/lovrenta.svg' ELSE logo_url END",
    "favicon_url": "CASE WHEN favicon_url IS NULL OR favicon_url = '/brand/loventra.svg' THEN '/brand/lovrenta.svg' ELSE favicon_url END",
    "revision": "revision + 1",
}


def docker(
    *args: str,
    env: Mapping[str, str] | None = None,
    stdin: BinaryIO | None = None,
    stdout: int | None = None,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["docker", *args], check=True, env=env, stdin=stdin, stdout=stdout)


def capture(*args: str) -> bytes:
    return subprocess.check_output(["docker", *args])


def archive_index(path: Path) -> dict[str, tuple[int, str]]:
    result: dict[str, tuple[int, str]] = {}
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            if member.isdir() and member.name in (".", "./"):
                continue
            key = member.name.removeprefix("./")
            if (
                not member.isfile()
                or len(key) != 32
                or any(c not in "0123456789abcdef" for c in key)
                or key in result
            ):
                raise SystemExit("Unexpected media archive member")
            stream = archive.extractfile(member)
            if stream is None:
                raise SystemExit("Media archive member unavailable")
            with stream:
                digest = hashlib.sha256()
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                result[key] = (member.size, digest.hexdigest())
    return result


def drill(folder: Path, backend_image: str, postgres_image: str, upgrade: bool = False) -> None:
    manifest = verify(folder)
    expected = archive_index(folder / "media.tar.gz")
    name = "svidanie-restore-" + uuid4().hex[:12]
    volume = name + "-media"
    env = dict(os.environ, POSTGRES_PASSWORD=uuid4().hex + uuid4().hex)
    db_created = False
    volume_created = False
    try:
        docker(
            "run",
            "-d",
            "--rm",
            "--network",
            "none",
            "--name",
            name,
            "-e",
            "POSTGRES_PASSWORD",
            "-e",
            "POSTGRES_USER=svidanie",
            "-e",
            "POSTGRES_DB=svidanie",
            postgres_image,
            env=env,
            stdout=subprocess.DEVNULL,
        )
        db_created = True
        for _ in range(60):
            ready = subprocess.run(
                [
                    "docker",
                    "exec",
                    name,
                    "pg_isready",
                    "-h",
                    "127.0.0.1",
                    "-U",
                    "svidanie",
                    "-d",
                    "svidanie",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if ready.returncode == 0:
                break
            time.sleep(1)
        else:
            raise SystemExit("Recovery database did not start")
        with (folder / "database.dump").open("rb") as stream:
            docker(
                "exec",
                "-i",
                name,
                "pg_restore",
                "-U",
                "svidanie",
                "-d",
                "svidanie",
                "--exit-on-error",
                "--single-transaction",
                "--no-owner",
                "--no-privileges",
                stdin=stream,
            )
        rows = (
            capture(
                "exec",
                name,
                "psql",
                "-U",
                "svidanie",
                "-d",
                "svidanie",
                "-At",
                "-F",
                "|",
                "-c",
                "SELECT replace(id::text, '-', ''), size FROM media_assets ORDER BY id",
            )
            .decode()
            .splitlines()
        )
        for row in rows:
            key, size = row.split("|")
            if key not in expected or expected[key][0] != int(size):
                raise SystemExit("Restored database media reference missing or size mismatch")
        docker("volume", "create", volume, stdout=subprocess.DEVNULL)
        volume_created = True
        mount = f"type=volume,src={volume},dst=/var/lib/platform-media"
        with (folder / "media.tar.gz").open("rb") as stream:
            docker(
                "run",
                "--rm",
                "-i",
                "--network",
                "none",
                "--mount",
                mount,
                "--entrypoint",
                "tar",
                backend_image,
                "-C",
                "/var/lib/platform-media",
                "-xzf",
                "-",
                "--no-same-owner",
                stdin=stream,
            )
        code = "import hashlib,json; from pathlib import Path; print(json.dumps({p.name:[p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest()] for p in Path('/var/lib/platform-media').iterdir() if p.is_file()}))"
        restored = cast(
            dict[str, list[int | str]],
            json.loads(
                capture(
                    "run",
                    "--rm",
                    "--network",
                    "none",
                    "--mount",
                    mount + ",readonly",
                    "--entrypoint",
                    "python",
                    backend_image,
                    "-c",
                    code,
                )
            ),
        )
        if "database" in manifest:

            def psql_command(sql: str) -> list[str]:
                return [
                    "docker",
                    "exec",
                    name,
                    "psql",
                    "-X",
                    "-U",
                    "svidanie",
                    "-d",
                    "svidanie",
                    "-At",
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-c",
                    sql,
                ]

            actual = database_fingerprints(psql_command)
            if {key: actual.get(key) for key in manifest["database"]} != manifest["database"]:
                raise SystemExit("Restored database fingerprint mismatch")
            print(
                "RESTORE_DB_FINGERPRINT_PASS",
                {table: value["rows"] for table, value in actual.items()},
            )
        if restored != {k: list(v) for k, v in expected.items()}:
            raise SystemExit("Restored media checksum mismatch")
        print(
            "RESTORE_DB_COUNTS",
            capture(
                "exec",
                name,
                "psql",
                "-U",
                "svidanie",
                "-d",
                "svidanie",
                "-At",
                "-c",
                "SELECT (SELECT count(*) FROM creators), (SELECT count(*) FROM invitations), (SELECT count(*) FROM payment_orders), (SELECT count(*) FROM finance_events)",
            )
            .decode()
            .strip(),
        )
        print(
            "RESTORE_SCHEMA",
            capture(
                "exec",
                name,
                "psql",
                "-U",
                "svidanie",
                "-d",
                "svidanie",
                "-At",
                "-c",
                "SELECT version_num FROM alembic_version",
            )
            .decode()
            .strip(),
        )
        if upgrade:

            def query(sql: str) -> bytes:
                return capture(
                    "exec",
                    name,
                    "psql",
                    "-X",
                    "-U",
                    "svidanie",
                    "-d",
                    "svidanie",
                    "-At",
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-c",
                    sql,
                )

            revision_sql = "SELECT version_num FROM alembic_version"
            previous_revision = query(revision_sql).decode().strip()
            stable: dict[str, tuple[str, str]] = {}
            brand_upgrade: dict[str, tuple[str, str]] = {}
            for table in CRITICAL_TABLES:
                columns = (
                    query(
                        f"SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='{table}' ORDER BY ordinal_position"
                    )
                    .decode()
                    .splitlines()
                )
                if not columns:
                    continue
                if any(not col.replace("_", "").isalnum() for col in columns):
                    raise SystemExit("Unexpected column name")
                fields = ", ".join('"' + col + '"' for col in columns)
                where = (
                    " WHERE id=1"
                    if table == "payment_tariffs"
                    and len(query("SELECT id FROM payment_tariffs").splitlines()) == 1
                    else ""
                )
                key = ordering_key(table)
                sql = f"SELECT row_to_json(t)::text FROM (SELECT {fields} FROM public.{table}{where} ORDER BY {key}) t"
                stable[table] = (sql, hashlib.sha256(query(sql)).hexdigest())
                if previous_revision < "0032" and table == "platform_branding":
                    # Check all deterministic values, including the complete custom branding.
                    retained = [col for col in columns if col != "updated_at"]
                    actual_fields = ", ".join(f'"{col}"' for col in retained)
                    expressions = BRAND_UPGRADE_COLUMNS.copy() if previous_revision < "0031" else {}
                    old_assets = "'/brand/lovrenta.svg', '/brand/loventra.svg'"
                    logo = expressions.get("logo_url", "logo_url")
                    favicon = expressions.get("favicon_url", "favicon_url")
                    changed = f"(({logo}) IN ({old_assets}) OR ({favicon}) IN ({old_assets}))"
                    for field, value in (("logo_url", logo), ("favicon_url", favicon)):
                        expressions[field] = (
                            f"CASE WHEN ({value}) IN ({old_assets}) THEN '/brand/Lovrenta-transparent.svg' ELSE ({value}) END"
                        )
                    expressions["revision"] = (
                        f"({expressions.get('revision', 'revision')}) + CASE WHEN {changed} THEN 1 ELSE 0 END"
                    )
                    expected_fields = ", ".join(
                        f'{expressions.get(col, col)} AS "{col}"' for col in retained
                    )
                    snapshot = "SELECT row_to_json(t)::text FROM (SELECT {} FROM public.platform_branding ORDER BY id) t"
                    brand_upgrade[table] = (
                        snapshot.format(actual_fields),
                        hashlib.sha256(query(snapshot.format(expected_fields))).hexdigest(),
                    )
                if previous_revision < "0031" and table == "legal_revisions":
                    # Publishing a new legal revision must keep each existing revision intact.
                    ids = [
                        UUID(value)
                        for value in query("SELECT id FROM legal_revisions").decode().splitlines()
                    ]
                    history = (
                        "id IN (" + ", ".join(f"'{value}'" for value in ids) + ")"
                        if ids
                        else "false"
                    )
                    history_sql = f"SELECT row_to_json(t)::text FROM (SELECT {fields} FROM public.legal_revisions WHERE {history} ORDER BY id) t"
                    brand_upgrade[table] = (
                        history_sql,
                        hashlib.sha256(query(history_sql)).hexdigest(),
                    )
            upgrade_env = dict(
                env,
                POSTGRES_HOST="127.0.0.1",
                POSTGRES_DB="svidanie",
                POSTGRES_USER="svidanie",
                PAYMENT_MODE="disabled",
                TELEGRAM_AUTH_ENABLED="false",
                BOT_ENABLED="false",
                DEPLOYMENT_MODE="local",
            )
            common = [
                "run",
                "--rm",
                "--pull",
                "never",
                "--network",
                "container:" + name,
                "-e",
                "POSTGRES_PASSWORD",
                "-e",
                "POSTGRES_HOST",
                "-e",
                "POSTGRES_DB",
                "-e",
                "POSTGRES_USER",
                "-e",
                "PAYMENT_MODE",
                "-e",
                "TELEGRAM_AUTH_ENABLED",
                "-e",
                "BOT_ENABLED",
                "-e",
                "DEPLOYMENT_MODE",
                "--entrypoint",
                "alembic",
                backend_image,
            ]
            docker(*common, "upgrade", "head", env=upgrade_env)
            docker(*common, "check", env=upgrade_env)
            current_revision = query(revision_sql).decode().strip()
            if current_revision >= "0031":
                stable.update(brand_upgrade)
            for table, (sql, expected_hash) in stable.items():
                if hashlib.sha256(query(sql)).hexdigest() != expected_hash:
                    raise SystemExit("Upgrade changed existing rows: " + table)
            print(
                "RESTORE_UPGRADE_PASS",
                current_revision,
                "preserved_tables=" + str(len(stable)),
            )
        print(
            "RESTORE_DRILL_PASS",
            f"media_files={len(restored)}",
            f"media_references={len(rows)}",
            f"orphan_files={len(restored) - len(rows)}",
        )
    finally:
        if db_created:
            docker("rm", "-f", "-v", name, stdout=subprocess.DEVNULL)
        if volume_created:
            docker("volume", "rm", volume, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--backend-image", required=True)
    parser.add_argument("--postgres-image", default="postgres:18-alpine")
    parser.add_argument(
        "--upgrade",
        action="store_true",
        help="Rehearse forward migration on restored isolated data",
    )
    args = parser.parse_args()
    drill(args.folder, args.backend_image, args.postgres_image, args.upgrade)
