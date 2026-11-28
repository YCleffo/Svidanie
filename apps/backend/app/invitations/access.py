import hashlib
import hmac
from datetime import UTC, datetime, timedelta

from anyio import to_thread
from fastapi import HTTPException, Request, Response

from app.auth.router import password_limiter
from app.auth.security import hash_password, verify_password
from app.config import settings
from app.invitations.contracts import AccessSettings, AccessStatus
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


def status(row: Invitation, request: Request) -> AccessStatus:
    now = datetime.now(UTC)
    if row.opens_at and row.opens_at > now:
        return AccessStatus(opens_at=row.opens_at, state="scheduled")
    if not grant_valid(row, request.cookies.get(COOKIE), now):
        return AccessStatus(opens_at=row.opens_at, state="pin_required")
    return AccessStatus(opens_at=row.opens_at, state="ready")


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
    if "pin" in payload.model_fields_set:
        row.pin_hash = (
            await to_thread.run_sync(hash_password, payload.pin, limiter=password_limiter)
            if payload.pin is not None
            else None
        )
        row.pin_failed_attempts = 0
        row.pin_locked_until = None


async def verify_pin(row: Invitation, pin: str) -> int:
    now = datetime.now(UTC)
    if row.opens_at and row.opens_at > now:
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
