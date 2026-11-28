"""Run only against an isolated Compose project with a synthetic Telegram token."""
import base64
import hashlib
import io
import wave
import hmac
import json
import os
import subprocess
import time
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener

project = os.environ["IDENTITY_TEST_PROJECT"]
assert project in {"svidanie-identity-test", "svidanie-ci"}, "Isolated project required"
base = os.environ["E2E_BASE_URL"]
token = os.environ["TELEGRAM_BOT_TOKEN"]
assert token == "synthetic-test-token"
assert urlsplit(base).hostname == "127.0.0.1"


def client():
    return build_opener(HTTPCookieProcessor(CookieJar()))


def req(browser, path, method="GET", body=None, expected=200, origin=base):
    data = None if body is None else json.dumps(body).encode()
    request = Request(base + "/api/" + path, data=data, method=method, headers={"Origin": origin, "Content-Type": "application/json"})
    try:
        with browser.open(request, timeout=10) as response:
            assert response.status == expected, (path, response.status, expected)
            raw = response.read()
            return json.loads(raw) if raw else None
    except HTTPError as error:
        assert error.code == expected, (path, error.code, expected)
        return None


def signed(user_id=123456789):
    fields = {"auth_date": str(int(time.time())), "query_id": "test-query", "user": json.dumps({"id": user_id, "first_name": "Synthetic"})}
    secret = hmac.digest(b"WebAppData", token.encode(), "sha256")
    fields["hash"] = hmac.new(secret, "\n".join(f"{k}={v}" for k, v in sorted(fields.items())).encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


a, b = client(), client()
assert req(a, "identity/status")["telegram_enabled"]
req(a, "identity/me", expected=401)
req(a, "identity/challenge", "POST", expected=403, origin="https://foreign.invalid")
data = signed()
req(a, "identity/miniapp", "POST", {"init_data": data}, expected=204)
first = req(a, "identity/me")
assert first["display_name"] == "Synthetic"
req(a, "auth/me", expected=401)
req(b, "identity/miniapp", "POST", {"init_data": data}, expected=409)
req(a, "identity/logout", "POST", expected=204)
req(a, "identity/me", expected=401)
challenge = req(a, "identity/challenge", "POST")
code = parse_qs(urlsplit(challenge["url"]).query)["start"][0][6:]
assert req(a, "identity/poll", "POST")["status"] == "pending"
assert req(b, "identity/poll", "POST")["status"] == "expired"
# Simulate the trusted bot service directly; no Telegram network requests.
subprocess.run(["docker", "compose", "-p", project, "exec", "-T", "backend", "python", "-c",
    "import asyncio,sys; from app.identity.service import approve; from app.identity.security import TelegramIdentity; runner=asyncio.Runner(); assert runner.run(approve(sys.argv[1], TelegramIdentity(id=123456789,first_name='Synthetic'))); assert not runner.run(approve(sys.argv[1], TelegramIdentity(id=987654321,first_name='Other'))); runner.close()" , code], check=True)
assert req(b, "identity/poll", "POST")["status"] == "expired"
assert req(a, "identity/poll", "POST")["status"] == "authenticated"
assert req(a, "identity/me")["id"] == first["id"]
assert req(a, "identity/poll", "POST")["status"] == "expired"
# Verify media processing, private access, and deletion against the isolated volume.
def raw_upload(browser, kind, payload, expected=201):
    r = Request(base + "/api/media/" + kind, data=payload, method="POST", headers={"Origin": base, "Content-Type": "application/octet-stream"})
    try:
        with browser.open(r, timeout=85) as response:
            assert response.status == expected
            return json.loads(response.read())
    except HTTPError as error:
        assert error.code == expected, (kind, error.code, expected)

def read_asset(browser, asset, expected=200):
    try:
        with browser.open(base + "/api/media/" + asset["id"] + "/content", timeout=10) as response:
            assert response.status == expected
            assert response.headers["Content-Type"] == asset["mime"]
            assert len(response.read()) == asset["size"]
    except HTTPError as error:
        assert error.code == expected

def fixture(code):
    result = subprocess.check_output(["docker", "compose", "-p", project, "exec", "-T", "backend", "python", "-c", code])
    return base64.b64decode(result.strip())

raw_upload(b, "image", b"not an image", expected=401)
raw_upload(a, "image", b"<svg/>", expected=422)
png = fixture("import io,base64; from PIL import Image; b=io.BytesIO(); Image.new('RGB',(64,64),'red').save(b,format='PNG'); print(base64.b64encode(b.getvalue()).decode())")
heic = fixture("import io,base64; from PIL import Image; from pillow_heif import register_heif_opener; register_heif_opener(); b=io.BytesIO(); Image.new('RGB',(64,64),'red').save(b,format='HEIF'); print(base64.b64encode(b.getvalue()).decode())")
wav = io.BytesIO()
with wave.open(wav, "wb") as audio:
    audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
    audio.writeframes(b"\x00\x00" * 16000)
mp4 = fixture("import base64,subprocess,tempfile,pathlib; d=tempfile.TemporaryDirectory(); p=pathlib.Path(d.name)/'a.mp4'; subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64:r=10','-t','1','-c:v','libx264','-pix_fmt','yuv420p',str(p)],check=True); print(base64.b64encode(p.read_bytes()).decode())")
assets = [raw_upload(a, "image", png), raw_upload(a, "image", heic), raw_upload(a, "audio", wav.getvalue()), raw_upload(a, "video", mp4)]
assert [item["mime"] for item in assets] == ["image/webp", "image/webp", "audio/mpeg", "video/mp4"]
req(b, "identity/miniapp", "POST", {"init_data": signed(987654321)}, expected=204)
for asset in assets:
    read_asset(a, asset)
    read_asset(b, asset, expected=404)
    req(b, "media/" + asset["id"], "DELETE", expected=404)
assert len(req(a, "media")) == 4
assert req(b, "media") == []
req(a, "media/" + assets[0]["id"], "DELETE", expected=204)
read_asset(a, assets[0], expected=404)
# Force expiry only inside this isolated database, then invoke the same cleanup routine.
subprocess.run(["docker", "compose", "-p", project, "exec", "-T", "postgres", "psql", "-U", "svidanie", "-d", "svidanie", "-v", "ON_ERROR_STOP=1", "-c", "UPDATE media_assets SET expires_at = now() - interval '1 minute'"], check=True)
subprocess.run(["docker", "compose", "-p", project, "exec", "-T", "backend", "python", "-c", "import asyncio; from app.media.cleanup import cleanup; asyncio.run(cleanup())"], check=True)
assert req(a, "media") == []
print("MEDIA_SMOKE_PASS")
req(a, "identity/logout", "POST", expected=204)
req(a, "identity/me", expected=401)
print("IDENTITY_SMOKE_PASS")
