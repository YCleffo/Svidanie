"""Bounded rate-limit smoke against the isolated Compose proxy."""

from collections import Counter

import httpx

from app.config import settings


def main():
    if (
        settings.payment_mode != "mock"
        or settings.payment_test_guard != "isolated-ci-only"
        or settings.telegram_bot_token != "synthetic-test-token"
    ):
        raise SystemExit("Isolated synthetic stack required")
    origin = settings.auth_origins.split(",")[0].strip()
    with httpx.Client(
        base_url="http://nginx",
        headers={"Origin": origin},
        timeout=5,
        trust_env=False,
    ) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/payments/config").json()["mode"] == "mock"
        results = Counter(client.post("/api/identity/poll").status_code for _ in range(16))
        assert set(results) == {200, 429}, results
        assert client.get("/api/health").status_code == 200
        print("PRIVACY_RATE_SMOKE_PASS", dict(results))


if __name__ == "__main__":
    main()
