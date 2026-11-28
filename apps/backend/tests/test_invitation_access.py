from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import Request
from pydantic import ValidationError

from app.invitations.access import (
    GRANT_SECONDS,
    configure,
    grant_valid,
    signature,
    status,
    verify_pin,
)
from app.invitations.contracts import AccessSettings
from app.invitations.models import Invitation


def test_validation() -> None:
    for pin in ("123", "1234567", "abcdef", "\uff11\uff12\uff13\uff14\uff15\uff16"):
        with pytest.raises(ValidationError):
            AccessSettings(pin=pin)
    with pytest.raises(ValidationError):
        AccessSettings.model_validate({"opens_at": "2026-12-01T12:00:00"})


@pytest.mark.anyio
async def test_access_grant_and_lockout() -> None:
    row = Invitation(id=uuid4(), token="a" * 43, pin_failed_attempts=0)
    request = Request({"type": "http", "headers": []})
    await configure(row, AccessSettings(pin="001234"))
    assert row.pin_hash and row.pin_hash != "001234"
    assert status(row, request).state == "pin_required"
    now = datetime.now(UTC)
    row.opens_at = now + timedelta(hours=1)
    assert status(row, request).state == "scheduled"
    assert await verify_pin(row, "001234") == 423
    row.opens_at = now - timedelta(hours=1)
    for _ in range(5):
        assert await verify_pin(row, "999999") == 403
    assert await verify_pin(row, "001234") == 429
    row.pin_locked_until = now - timedelta(seconds=1)
    assert await verify_pin(row, "001234") == 204
    expiry = int(now.timestamp()) + GRANT_SECONDS
    grant = f"{expiry}.{signature(row, expiry)}"
    assert grant_valid(row, grant, now)
    assert not grant_valid(row, grant + "x", now)
    assert not grant_valid(row, grant, now + timedelta(days=2))
    old = row.pin_hash
    await configure(row, AccessSettings())
    assert row.pin_hash == old
    row.token = "b" * 43
    assert not grant_valid(row, grant, now)
    await configure(row, AccessSettings(pin=None, opens_at=None))
    assert status(row, request).state == "ready"
