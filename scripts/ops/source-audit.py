import re
import subprocess
from pathlib import Path

paths = sorted(
    set(
        subprocess.check_output(["git", "ls-files", "-c", "-o", "--exclude-standard", "-z"])
        .decode()
        .split("\0")
    )
    - {""}
)
patterns = {
    "private_key": rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    "telegram_token": rb"(?<![A-Za-z0-9])\d{6,12}:[A-Za-z0-9_-]{30,}(?![A-Za-z0-9_-])",
    "github_token": rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})",
    "api_token": rb"(?:sk-live-[A-Za-z0-9_-]{16,}|sk_live_[A-Za-z0-9_-]{16,}|live_[A-Za-z0-9]{30,}|AKIA[A-Z0-9]{16})",
    "credential_url": rb"https?://[^\s/@:]+:[^\s/@]+@[^\s/]+",
}
bad: list[tuple[str, str]] = []
for name in paths:
    p = Path(name)
    if not p.is_file():
        continue
    if (
        (p.name.startswith(".env") and p.name != ".env.example")
        or p.suffix.lower()
        in {".pem", ".key", ".p12", ".pfx", ".dump", ".sqlite", ".db", ".zip", ".whl"}
        or p.stat().st_size > 5_000_000
    ):
        bad.append((name, "sensitive/large file"))
        continue
    data = p.read_bytes()
    for tag, pattern in patterns.items():
        # Exact negative-test URL, not a real credential.
        candidate = data
        if name == "apps/backend/tests/test_branding.py" and tag == "credential_url":
            candidate = candidate.replace(b"https://" + b"user:pass@example.com/a", b"")
        if name == "apps/frontend/tests/site-seo.test.ts" and tag == "credential_url":
            candidate = candidate.replace(b"'https://" + b"user:pass@example.com'", b"")
        if re.search(pattern, candidate):
            bad.append((name, tag))
print("candidate files:", len(paths))
for name, tag in bad:
    print(tag, name)
print("findings:", len(bad))
raise SystemExit(bool(bad))
