import hashlib
import hmac
from datetime import UTC, datetime, timedelta

from anyio import to_thread
from fastapi import HTTPException, Request, Response

from app.auth.router import password_limiter
from app.auth.security import hash_password, verify_password
from app.config import settings
from app.invitations.contracts import AccessSettings, AccessStatus, Opening, ScenarioCustomization
from app.invitations.models import Invitation

COOKIE = "invitation_access"
GRANT_SECONDS = 24 * 3600
PUBLICATION_DAYS = 30


def signature(row: Invitation, expiry: int) -> str:
    assert row.pin_hash is not None
    return hmac.new(
        row.pin_hash.encode(),
        f"invitation-access-v1:{row.id}:{row.token}:{expiry}".encode(),
        hashlib.sha256,
    ).hexdigest()


def grant_valid(row: Invitation, grant: str | None, now: datetime) -> bool:
    if row.pin_hash is None:
        return True
    if not grant or len(grant) > 90:
        return False
    try:
        expiry_raw, mac = grant.split(".", 1)
        expiry = int(expiry_raw)
        if not int(now.timestamp()) < expiry <= int(now.timestamp()) + GRANT_SECONDS:
            return False
        return hmac.compare_digest(signature(row, expiry), mac)
    except (ValueError, TypeError):
        return False


def opening_of(row: Invitation) -> Opening | None:
    raw = (row.content or {}).get("scenario", {})
    return ScenarioCustomization.model_validate(raw or {}).opening


def relative_timer(row: Invitation) -> Opening | None:
    opening = opening_of(row)
    return (
        opening if opening and opening.mode == "scheduled" and opening.timing == "on_open" else None
    )


def start_timer(row: Invitation, now: datetime) -> None:
    opening = relative_timer(row)
    if opening and row.opens_at is None:
        row.opens_at = now + timedelta(seconds=opening.delay_seconds)


def waiting(row: Invitation, now: datetime) -> bool:
    return (row.opens_at is not None and row.opens_at > now) or (
        row.opens_at is None and relative_timer(row) is not None
    )


def status(row: Invitation, request: Request) -> AccessStatus:
    now = datetime.now(UTC)
    if waiting(row, now):
        opening = opening_of(row)
        return AccessStatus(
            server_time=now,
            opens_at=row.opens_at,
            state="scheduled",
            hint=opening.hint if opening else "",
        )
    if not grant_valid(row, request.cookies.get(COOKIE), now):
        opening = opening_of(row)
        return AccessStatus(
            server_time=now,
            opens_at=row.opens_at,
            state="pin_required",
            pin_question=opening.pin_question if opening and opening.mode == "pin" else "",
            pin_digits=opening.pin_digits if opening and opening.mode == "pin" else 6,
        )
    return AccessStatus(server_time=now, opens_at=row.opens_at, state="ready")


def require_access(row: Invitation, request: Request) -> None:
    state = status(row, request).state
    if state == "scheduled":
        raise HTTPException(423, "Invitation not open yet")
    if state == "pin_required":
        raise HTTPException(403, "PIN required")


async def configure(row: Invitation, payload: AccessSettings) -> None:
    if "opens_at" in payload.model_fields_set:
        if payload.opens_at and payload.opens_at >= datetime.now(UTC) + timedelta(
            days=PUBLICATION_DAYS
        ):
            raise HTTPException(422, "Opening must be within 30 days")
        row.opens_at = payload.opens_at
    if "opening_pin" in payload.model_fields_set or "pin" in payload.model_fields_set:
        new_pin = payload.opening_pin if "opening_pin" in payload.model_fields_set else payload.pin
        row.pin_hash = (
            await to_thread.run_sync(hash_password, new_pin, limiter=password_limiter)
            if new_pin is not None
            else None
        )
        row.pin_failed_attempts = 0
        row.pin_locked_until = None


async def configure_opening(
    row: Invitation,
    payload: AccessSettings,
    opening: Opening | None,
    previous: Opening | None = None,
) -> None:
    if opening is None:
        if "opening_pin" in payload.model_fields_set:
            raise HTTPException(422, "Opening PIN requires PIN mode")
        await configure(row, payload)
        return
    prior_deadline = row.opens_at
    prior_pin = row.pin_hash
    new_pin = payload.opening_pin if "opening_pin" in payload.model_fields_set else payload.pin
    if opening.mode == "pin":
        if new_pin is not None:
            if len(new_pin) != opening.pin_digits:
                raise HTTPException(422, "Incorrect PIN length")
        elif (
            not prior_pin
            or "opening_pin" in payload.model_fields_set
            or "pin" in payload.model_fields_set
            or opening.pin_digits
            != (previous.pin_digits if previous and previous.mode == "pin" else 6)
        ):
            raise HTTPException(422, "PIN required")
        await configure(row, payload)
        row.opens_at = None
        return
    if new_pin is not None:
        raise HTTPException(422, "PIN requires PIN mode")
    await configure(row, payload)
    row.pin_hash = None
    row.pin_failed_attempts = 0
    row.pin_locked_until = None
    if opening.mode == "scheduled":
        if opening.timing == "on_open":
            row.opens_at = (
                prior_deadline
                if previous
                and previous.mode == "scheduled"
                and previous.timing == "on_open"
                and previous.delay_seconds == opening.delay_seconds
                else None
            )
        elif row.opens_at is None:
            raise HTTPException(422, "Opening time required")
    else:
        row.opens_at = None


async def verify_pin(row: Invitation, pin: str) -> int:
    now = datetime.now(UTC)
    if waiting(row, now):
        return 423
    if not row.pin_hash:
        return 404
    if row.pin_locked_until and row.pin_locked_until > now:
        return 429
    if not await to_thread.run_sync(verify_password, pin, row.pin_hash, limiter=password_limiter):
        row.pin_failed_attempts += 1
        if row.pin_failed_attempts >= 5:
            row.pin_failed_attempts = 0
            row.pin_locked_until = now + timedelta(minutes=15)
        return 403
    row.pin_failed_attempts = 0
    row.pin_locked_until = None
    return 204


def set_grant(row: Invitation, response: Response) -> None:
    expiry = int(datetime.now(UTC).timestamp()) + GRANT_SECONDS
    response.set_cookie(
        COOKIE,
        f"{expiry}.{signature(row, expiry)}",
        max_age=GRANT_SECONDS,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="strict",
        path=f"/api/public/invitations/{row.token}",
    )
    response.headers["Cache-Control"] = "no-store"
