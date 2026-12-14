"""Run only against an isolated Compose project with a synthetic Telegram token."""

import base64
import hashlib
import hmac
import io
import json
import os
import subprocess
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPResponse
from http.cookiejar import CookieJar
from typing import TypedDict, cast
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, OpenerDirector, Request, build_opener

project = os.environ["IDENTITY_TEST_PROJECT"]
assert project in {"svidanie-identity-test", "svidanie-ci"}, "Isolated project required"
base = os.environ["E2E_BASE_URL"]
token = os.environ["TELEGRAM_BOT_TOKEN"]
assert token == "synthetic-test-token"
assert urlsplit(base).hostname == "127.0.0.1"


def client(jar: CookieJar) -> OpenerDirector:
    return build_opener(HTTPCookieProcessor(jar))


def req(
    browser: OpenerDirector,
    path: str,
    method: str = "GET",
    body: dict[str, object] | None = None,
    expected: int = 200,
    origin: str = base,
) -> object:
    # Exercise the actual proxy's 12 writes/minute limit without exhausting its
    # shared sensitive-action bucket with a scripted burst of admin link changes.
    if path.startswith("auth/telegram/") and method == "POST":
        time.sleep(5.1)
    data = None if body is None else json.dumps(body).encode()
    request = Request(
        base + "/api/" + path,
        data=data,
        method=method,
        headers={"Origin": origin, "Content-Type": "application/json"},
    )
    try:
        with cast(HTTPResponse, browser.open(request, timeout=10)) as response:
            assert response.status == expected, (path, response.status, expected)
            raw = response.read()
            return json.loads(raw) if raw else None
    except HTTPError as error:
        assert error.code == expected, (path, error.code, expected)
        return None


def req_object(browser: OpenerDirector, path: str, method: str = "GET") -> dict[str, object]:
    result = req(browser, path, method)
    assert isinstance(result, dict), "Expected JSON object"
    return cast(dict[str, object], result)


def req_list(browser: OpenerDirector, path: str) -> list[object]:
    result = req(browser, path)
    assert isinstance(result, list), "Expected JSON list"
    return cast(list[object], result)


def string_field(row: dict[str, object], key: str) -> str:
    value = row[key]
    assert isinstance(value, str), f"Expected string field: {key}"
    return value


def signed(user_id: int = 123456789) -> str:
    fields = {
        "auth_date": str(int(time.time())),
        "query_id": "test-query",
        "user": json.dumps({"id": user_id, "first_name": "Synthetic"}),
    }
    secret = hmac.digest(b"WebAppData", token.encode(), "sha256")
    fields["hash"] = hmac.new(
        secret, "\n".join(f"{k}={v}" for k, v in sorted(fields.items())).encode(), hashlib.sha256
    ).hexdigest()
    return urlencode(fields)


a_jar, b_jar = CookieJar(), CookieJar()
a, b = client(a_jar), client(b_jar)
assert req_object(a, "identity/status")["telegram_enabled"]
req(a, "identity/me", expected=401)
req(a, "identity/challenge", "POST", expected=403, origin="https://foreign.invalid")
data = signed()
req(a, "identity/miniapp", "POST", {"init_data": data}, expected=204)
first = req_object(a, "identity/me")
assert first["display_name"] == "Synthetic"
req(a, "auth/me", expected=401)
req(b, "identity/miniapp", "POST", {"init_data": data}, expected=409)
req(a, "identity/logout", "POST", expected=204)
req(a, "identity/me", expected=401)
challenge = req_object(a, "identity/challenge", "POST")
code = parse_qs(urlsplit(string_field(challenge, "url")).query)["start"][0][6:]
assert req_object(a, "identity/poll", "POST")["status"] == "pending"
assert req_object(b, "identity/poll", "POST")["status"] == "expired"
# Simulate the trusted bot service directly; no Telegram network requests.
subprocess.run(
    [
        "docker",
        "compose",
        "-p",
        project,
        "exec",
        "-T",
        "backend",
        "python",
        "-c",
        "import asyncio,sys; from app.identity.service import approve; from app.identity.security import TelegramIdentity; runner=asyncio.Runner(); assert runner.run(approve(sys.argv[1], TelegramIdentity(id=123456789,first_name='Synthetic'))); assert not runner.run(approve(sys.argv[1], TelegramIdentity(id=987654321,first_name='Other'))); runner.close()",
        code,
    ],
    check=True,
)
assert req_object(b, "identity/poll", "POST")["status"] == "expired"
# Two simultaneous polls for the same approved browser challenge must issue
# exactly one session. Share only the challenge cookie, not a mutable CookieJar.
poll_cookie = next(cookie for cookie in a_jar if cookie.name == "creator_login")
second_jar = CookieJar()
second_jar.set_cookie(poll_cookie)
second = client(second_jar)


def poll(browser: OpenerDirector) -> dict[str, object]:
    return req_object(browser, "identity/poll", "POST")


with ThreadPoolExecutor(max_workers=2) as pool:
    polls = list(pool.map(poll, (a, second)))
assert sorted(string_field(result, "status") for result in polls) == ["authenticated", "expired"]
a = (a, second)[next(i for i, result in enumerate(polls) if result["status"] == "authenticated")]
assert req_object(a, "identity/me")["id"] == first["id"]
print("IDENTITY_CONCURRENT_POLL_PASS")
assert req_object(a, "identity/poll", "POST")["status"] == "expired"


# Verify media processing, private access, and deletion against the isolated volume.
def raw_upload(browser: OpenerDirector, kind: str, payload: bytes, expected: int = 201) -> object:
    r = Request(
        base + "/api/media/" + kind,
        data=payload,
        method="POST",
        headers={"Origin": base, "Content-Type": "application/octet-stream"},
    )
    try:
        with cast(HTTPResponse, browser.open(r, timeout=85)) as response:
            assert response.status == expected
            return json.loads(response.read())
    except HTTPError as error:
        assert error.code == expected, (kind, error.code, expected)


class MediaAssetResponse(TypedDict):
    id: str
    mime: str
    size: int


def upload_asset(browser: OpenerDirector, kind: str, payload: bytes) -> MediaAssetResponse:
    data = raw_upload(browser, kind, payload)
    assert isinstance(data, dict), "Expected media object"
    row = cast(dict[str, object], data)
    size = row["size"]
    assert isinstance(size, int)
    return {"id": string_field(row, "id"), "mime": string_field(row, "mime"), "size": size}


def read_asset(browser: OpenerDirector, asset: MediaAssetResponse, expected: int = 200) -> None:
    try:
        with cast(
            HTTPResponse, browser.open(base + "/api/media/" + asset["id"] + "/content", timeout=10)
        ) as response:
            assert response.status == expected
            assert response.headers["Content-Type"] == asset["mime"]
            assert len(response.read()) == asset["size"]
    except HTTPError as error:
        assert error.code == expected


def fixture(code: str) -> bytes:
    result = subprocess.check_output(
        ["docker", "compose", "-p", project, "exec", "-T", "backend", "python", "-c", code]
    )
    return base64.b64decode(result.strip())


raw_upload(b, "image", b"not an image", expected=401)
raw_upload(a, "image", b"<svg/>", expected=422)
png = fixture(
    "import io,base64; from PIL import Image; b=io.BytesIO(); Image.new('RGB',(64,64),'red').save(b,format='PNG'); print(base64.b64encode(b.getvalue()).decode())"
)
heic = fixture(
    "import io,base64; from PIL import Image; from pillow_heif import register_heif_opener; register_heif_opener(); b=io.BytesIO(); Image.new('RGB',(64,64),'red').save(b,format='HEIF'); print(base64.b64encode(b.getvalue()).decode())"
)
wav = io.BytesIO()
with wave.open(wav, "wb") as audio:
    audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
    audio.writeframes(b"\x00\x00" * 16000)
mp4 = fixture(
    "import base64,subprocess,tempfile,pathlib; d=tempfile.TemporaryDirectory(); p=pathlib.Path(d.name)/'a.mp4'; subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64:r=10','-t','1','-c:v','libx264','-pix_fmt','yuv420p',str(p)],check=True); print(base64.b64encode(p.read_bytes()).decode())"
)
assets = [
    upload_asset(a, "image", png),
    upload_asset(a, "image", heic),
    upload_asset(a, "audio", wav.getvalue()),
    upload_asset(a, "video", mp4),
]
assert [item["mime"] for item in assets] == ["image/webp", "image/webp", "audio/mpeg", "video/mp4"]
req(b, "identity/miniapp", "POST", {"init_data": signed(987654321)}, expected=204)
for asset in assets:
    read_asset(a, asset)
    read_asset(b, asset, expected=404)
    req(b, "media/" + asset["id"], "DELETE", expected=404)
assert len(req_list(a, "media")) == 4
assert req(b, "media") == []
req(a, "admin/media?include_total=true", expected=401)
if project == "svidanie-ci":
    admin = client(CookieJar())
    req(
        admin,
        "auth/login",
        "POST",
        {"login": os.environ["E2E_ADMIN_LOGIN"], "password": os.environ["E2E_ADMIN_PASSWORD"]},
    )
    # The existing administrator must explicitly bind and confirm a Telegram identity.
    admin_password = os.environ["E2E_ADMIN_PASSWORD"]
    req(a, "auth/telegram", expected=401)
    req(admin, "auth/telegram/challenge", "POST", {"password": "wrong"}, expected=401)
    req(
        admin,
        "auth/telegram/challenge",
        "POST",
        {"password": admin_password},
        expected=403,
        origin="https://foreign.invalid",
    )

    def admin_link(telegram_id: int) -> str:
        challenge_data = cast(
            dict[str, object],
            req(admin, "auth/telegram/challenge", "POST", {"password": admin_password}),
        )
        code = parse_qs(urlsplit(string_field(challenge_data, "url")).query)["start"][0][4:]
        subprocess.run(
            [
                "docker",
                "compose",
                "-p",
                project,
                "exec",
                "-T",
                "backend",
                "python",
                "-c",
                "import asyncio,sys; from app.auth.telegram_link import confirm_from_bot; from app.identity.security import TelegramIdentity; runner=asyncio.Runner(); user=TelegramIdentity(id=int(sys.argv[2]),first_name='Synthetic'); assert runner.run(confirm_from_bot(sys.argv[1],user)); assert not runner.run(confirm_from_bot(sys.argv[1],user)); runner.close()",
                code,
                str(telegram_id),
            ],
            check=True,
        )
        assert req_object(admin, "auth/telegram")["candidate_id"] == telegram_id
        return string_field(challenge_data, "request_id")

    binding_id = admin_link(987654321)
    req(a, "auth/telegram/confirm", "POST", {"request_id": binding_id}, expected=401)
    req(admin, "auth/telegram/confirm", "POST", {"request_id": binding_id})
    assert req_object(admin, "auth/telegram")["telegram_id"] == 987654321
    req(admin, "auth/telegram/confirm", "POST", {"request_id": binding_id}, expected=409)
    binding_id = admin_link(123456789)
    assert req_object(admin, "auth/telegram")["telegram_id"] == 987654321
    req(admin, "auth/telegram/cancel", "POST", {"request_id": binding_id}, expected=204)
    assert req_object(admin, "auth/telegram")["telegram_id"] == 987654321
    binding_id = admin_link(123456789)
    req(admin, "auth/telegram/confirm", "POST", {"request_id": binding_id})
    assert req_object(admin, "auth/telegram")["telegram_id"] == 123456789
    req(admin, "auth/telegram/unlink", "POST", {"password": admin_password})
    assert req_object(admin, "auth/telegram")["telegram_id"] is None
    print("ADMIN_TELEGRAM_LINK_SMOKE_PASS")
    admin_assets = req_list(admin, "admin/media")
    assert len(admin_assets) == 4
    images = req_object(admin, "admin/media?include_total=true&kind=image&limit=1&offset=1")
    assert images == {"items": admin_assets[-1:], "total": 2}
    video = req_object(admin, "admin/media?include_total=true&search=video%2Fmp4")
    assert video == {"items": admin_assets[:1], "total": 1}
    read_asset(admin, assets[3], expected=401)

    review_command = [
        "docker",
        "compose",
        "-p",
        project,
        "exec",
        "-T",
        "backend",
        "python",
        "-m",
        "app.identity.review_access",
    ]
    review_login = "review-smoke"

    def review_password() -> str:
        output = subprocess.check_output(
            [*review_command, "issue", review_login, "--days", "1"], text=True
        )
        return next(
            line.removeprefix("Password: ")
            for line in output.splitlines()
            if line.startswith("Password: ")
        )

    reviewer_jar = CookieJar()
    reviewer = client(reviewer_jar)
    credentials: dict[str, object] = {"login": review_login, "password": review_password()}
    req(
        reviewer,
        "identity/review-login",
        "POST",
        credentials,
        expected=403,
        origin="https://foreign.invalid",
    )
    req(
        reviewer,
        "identity/review-login",
        "POST",
        {**credentials, "password": "wrong"},
        expected=401,
    )
    req(reviewer, "identity/review-login", "POST", credentials, expected=204)
    reviewer_id = string_field(req_object(reviewer, "identity/me"), "id")
    assert req_object(reviewer, "identity/me")["telegram_linked"] is False
    review_session = next(cookie for cookie in reviewer_jar if cookie.name == "creator_session")
    assert review_session.expires is not None and 0 < review_session.expires - time.time() <= 86400
    req(reviewer, "identity/notifications", "PUT", {"enabled": True}, expected=409)
    req(reviewer, "auth/me", expected=401)
    req(reviewer, "admin/creators", expected=401)
    assert req(reviewer, "invitations") == []
    read_asset(reviewer, assets[0], expected=404)
    summaries = cast(
        list[dict[str, object]], req_object(admin, "admin/creators?q=" + review_login)["items"]
    )
    assert len(summaries) == 1
    summary = summaries[0]
    assert summary["id"] == reviewer_id and summary["review_login"] == review_login
    assert summary["active_sessions"] == 1 and "review_password_hash" not in summary

    rotated: dict[str, object] = {**credentials, "password": review_password()}
    req(reviewer, "identity/me", expected=401)
    req(reviewer, "identity/review-login", "POST", credentials, expected=401)
    req(reviewer, "identity/review-login", "POST", rotated, expected=204)
    assert req_object(reviewer, "identity/me")["id"] == reviewer_id
    subprocess.run([*review_command, "revoke", review_login], check=True, capture_output=True)
    req(reviewer, "identity/me", expected=401)
    req(reviewer, "identity/review-login", "POST", rotated, expected=401)
    print("CREATOR_REVIEW_ACCESS_SMOKE_PASS")

req(a, "media/" + assets[0]["id"], "DELETE", expected=204)
read_asset(a, assets[0], expected=404)
# Force expiry only inside this isolated database, then invoke the same cleanup routine.
subprocess.run(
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
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        "UPDATE media_assets SET expires_at = now() - interval '1 minute'",
    ],
    check=True,
)
subprocess.run(
    [
        "docker",
        "compose",
        "-p",
        project,
        "exec",
        "-T",
        "backend",
        "python",
        "-c",
        "import asyncio; from app.media.cleanup import cleanup; asyncio.run(cleanup())",
    ],
    check=True,
)
assert req(a, "media") == []
print("MEDIA_SMOKE_PASS")
req(a, "identity/logout", "POST", expected=204)
req(a, "identity/me", expected=401)
print("IDENTITY_SMOKE_PASS")
