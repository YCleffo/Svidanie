"""Verify expiry enforcement against an isolated synthetic payment stack."""

import json
import os
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

project = os.environ["IDENTITY_TEST_PROJECT"]
base = os.environ["E2E_BASE_URL"].rstrip("/")
assert project in {"svidanie-identity-test", "svidanie-ci"}
assert os.environ["PAYMENT_MODE"] == "mock"
assert os.environ["TELEGRAM_BOT_TOKEN"] == "synthetic-test-token"
assert urlsplit(base).hostname == "127.0.0.1"
config = json.load(urlopen(base + "/api/payments/config", timeout=5))
assert config["mode"] == "mock"
token = (
    subprocess.check_output(
        [
            "docker",
            "compose",
            "-p",
            project,
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "svidanie",
            "-d",
            "svidanie",
            "-At",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            """WITH target AS (
        SELECT id FROM invitations WHERE status='published' AND token IS NOT NULL LIMIT 1
     ) UPDATE invitations SET expires_at=now()-interval '1 second'
       WHERE id IN (SELECT id FROM target) RETURNING token""",
        ],
        text=True,
    )
    .splitlines()[0]
    .strip()
)
assert len(token) == 43
path = base + "/api/public/invitations/" + token
routes: tuple[tuple[str, str, dict[str, object] | None], ...] = (
    ("", "GET", None),
    ("/access", "GET", None),
    ("/media/00000000-0000-4000-8000-000000000001", "GET", None),
    ("/unlock", "POST", {"pin": "001234"}),
    ("/open", "POST", None),
    ("/reply", "POST", {"decision": "declined", "answers": {}}),
)
for route, method, data in routes:
    req = Request(
        path + route,
        method=method,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Origin": base, "Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=5) as response:
            raise AssertionError(f"{route or '/'}: unexpected {response.status}")
    except HTTPError as exc:
        assert exc.code == 410, (route, exc.code)
print("INVITATION_EXPIRY_SMOKE_PASS: 6 routes return 410")
