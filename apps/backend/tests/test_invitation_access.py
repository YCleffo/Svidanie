from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request
from pydantic import ValidationError

from app.invitations.access import (
    GRANT_SECONDS,
    configure,
    configure_opening,
    grant_valid,
    signature,
    start_timer,
    status,
    verify_pin,
)
from app.invitations.contracts import AccessSettings, Opening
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


@pytest.mark.anyio
async def test_relative_opening_timer_and_variable_pin() -> None:
    row = Invitation(id=uuid4(), token="a" * 43, pin_failed_attempts=0)
    request = Request({"type": "http", "headers": []})
    timer = Opening(mode="scheduled", timing="on_open", delay_seconds=120)
    row.content = {"scenario": {"opening": timer.model_dump()}}
    await configure_opening(row, AccessSettings(opens_at=None), timer)
    assert status(row, request).state == "scheduled"
    assert row.opens_at is None
    assert await verify_pin(row, "123") == 423
    now = datetime.now(UTC)
    start_timer(row, now)
    assert row.opens_at == now + timedelta(seconds=120)
    start_timer(row, now + timedelta(seconds=30))
    assert row.opens_at == now + timedelta(seconds=120)
    await configure_opening(row, AccessSettings(opens_at=None), timer, timer)
    assert row.opens_at == now + timedelta(seconds=120)
    row.opens_at = now - timedelta(seconds=1)
    assert status(row, request).state == "ready"

    code = Opening(mode="pin", pin_question="Question?", pin_digits=3)
    row.content = {"scenario": {"opening": code.model_dump()}}
    with pytest.raises(HTTPException) as exc:
        await configure_opening(row, AccessSettings(opening_pin="1234"), code, timer)
    assert exc.value.status_code == 422
    await configure_opening(row, AccessSettings(opening_pin="007"), code, timer)
    assert row.opens_at is None
    assert row.pin_hash and "007" != row.pin_hash
    assert status(row, request).pin_question == "Question?"
    assert status(row, request).pin_digits == 3
    assert await verify_pin(row, "007") == 204
    previous_hash = row.pin_hash
    await configure_opening(row, AccessSettings(), code, code)
    assert row.pin_hash == previous_hash
    with pytest.raises(HTTPException):
        await configure_opening(row, AccessSettings(), Opening(mode="pin", pin_digits=4), code)
    none = Opening(mode="none")
    row.content = {"scenario": {"opening": none.model_dump()}}
    await configure_opening(row, AccessSettings(), none, code)
    assert row.pin_hash is None
    assert status(row, request).state == "ready"


@pytest.mark.parametrize(
    "effect", ["none", "confetti", "hearts", "sparkles", "stars", "petals", "balloons"]
)
def test_opening_effect_round_trip(effect: str) -> None:
    opening = Opening.model_validate({"mode": "envelope", "effect": effect})
    assert opening.model_dump()["effect"] == effect
    assert Opening(mode="envelope").effect == "confetti"


def test_invalid_opening_effect() -> None:
    with pytest.raises(ValidationError):
        Opening.model_validate({"mode": "envelope", "effect": "invalid"})
