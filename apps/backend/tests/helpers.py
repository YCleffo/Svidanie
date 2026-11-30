import hmac
import json
from collections.abc import Callable
from datetime import UTC, datetime
from urllib.parse import urlencode
from uuid import UUID, uuid4

import httpx
import pytest

from app.payments.models import PaymentOrder


def make_payment_order(
    *,
    mode: str = "mock",
    shop_id: str = "mock",
    status: str = "creating",
    amount_minor: int = 40000,
    product: str = "publication",
    provider_id: UUID | None = None,
) -> PaymentOrder:
    """Create an in-memory PaymentOrder instance for unit tests."""
    now = datetime.now(UTC)
    return PaymentOrder(
        id=uuid4(),
        invitation_id=uuid4(),
        creator_id=uuid4(),
        product=product,
        invitation_revision=1,
        amount_minor=amount_minor,
        label="Publication",
        mode=mode,
        shop_id=shop_id,
        return_url="https://example.invalid/account",
        status=status,
        provider_id=provider_id,
        created_at=now,
        updated_at=now,
    )


def patch_yookassa_client(
    monkeypatch: pytest.MonkeyPatch,
    target: str,
    handler: Callable[[httpx.Request], httpx.Response],
) -> None:
    """Replace httpx.AsyncClient in a provider module with a strict MockTransport client."""
    real_client = httpx.AsyncClient

    def client(
        *, auth: tuple[str, str], timeout: int, follow_redirects: bool, trust_env: bool
    ) -> httpx.AsyncClient:
        assert not follow_redirects and not trust_env
        return real_client(auth=auth, timeout=timeout, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(target, client)


def sign_init_data(now: int, token: str = "test-token", user_id: int = 123456) -> str:
    """Build a valid Telegram WebApp initData query string signed with HMAC-SHA256."""
    fields = {"auth_date": str(now), "user": json.dumps({"id": user_id, "first_name": "Test"})}
    secret = hmac.digest(b"WebAppData", token.encode(), "sha256")
    fields["hash"] = hmac.digest(
        secret, "\n".join(f"{k}={v}" for k, v in sorted(fields.items())).encode(), "sha256"
    ).hex()
    return urlencode(fields)
