import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from anyio import to_thread
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.contracts import LoginRequest
from app.auth.router import password_limiter, same_origin, sessions
from app.auth.security import DUMMY_HASH, new_token, token_digest, verify_password
from app.config import settings
from app.core.installation import telegram_settings
from app.identity.models import Creator, CreatorSession, InitReplay, LoginChallenge
from app.identity.security import validate_init_data
from app.identity.service import upsert_creator

router = APIRouter(prefix="/api/identity", tags=["identity"])
COOKIE = "creator_session"
CHALLENGE = "creator_login"
SESSION_DAYS = 90
SESSION_SECONDS = SESSION_DAYS * 86400


class CreatorView(BaseModel):
    id: UUID
    display_name: str
    username: str | None
    telegram_linked: bool = True
    miniapp: bool = Field(default=False, exclude=True)


class InitData(BaseModel):
    model_config = {"extra": "forbid"}
    init_data: str = Field(min_length=1, max_length=8192)


class ChallengeView(BaseModel):
    url: str
    expires_in: int = 300


class PollView(BaseModel):
    status: Literal["pending", "expired", "authenticated"]


def enabled() -> bool:
    return bool(
        telegram_settings().telegram_auth_enabled
        and telegram_settings().telegram_bot_token
        and re.fullmatch(r"[A-Za-z0-9_]{5,32}", telegram_settings().telegram_bot_username)
    )


def require_enabled() -> None:
    if not enabled():
        raise HTTPException(503, "Telegram login is not configured")


def cookie(response: Response, name: str, token: str, seconds: int) -> None:
    response.set_cookie(
        name,
        token,
        max_age=seconds,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="strict",
        path="/",
    )


def read_cookie(request: Request, name: str) -> str | None:
    value = request.cookies.get(name)
    return value if value and len(value) <= 128 else None


async def issue(
    db: AsyncSession,
    creator_id: UUID,
    request: Request,
    *,
    miniapp: bool = False,
    expires_at: datetime | None = None,
) -> str:
    # Avoid global expiry locks while issuing a session; retention handles cleanup.
    previous = read_cookie(request, COOKIE)
    if previous:
        await db.execute(
            delete(CreatorSession).where(CreatorSession.token_hash == token_digest(previous))
        )
    token = new_token()
    db.add(
        CreatorSession(
            token_hash=token_digest(token),
            creator_id=creator_id,
            miniapp=miniapp,
            expires_at=expires_at or datetime.now(UTC) + timedelta(days=SESSION_DAYS),
        )
    )
    return token


@router.get("/status")
async def status() -> dict[str, bool | str | None]:
    return {
        "telegram_enabled": enabled(),
        "telegram_bot_username": telegram_settings().telegram_bot_username if enabled() else None,
    }


@router.post("/review-login", status_code=204, dependencies=[Depends(same_origin)])
async def review_login(payload: LoginRequest, request: Request, response: Response) -> None:
    async with sessions() as db, db.begin():
        creator = await db.scalar(
            select(Creator)
            .where(
                Creator.telegram_id.is_(None),
                Creator.review_login == payload.login.strip().casefold(),
            )
            .with_for_update()
        )
        encoded = creator.review_password_hash if creator else None
        valid = await to_thread.run_sync(
            verify_password, payload.password, encoded or DUMMY_HASH, limiter=password_limiter
        )
        now = datetime.now(UTC)
        expires_at = creator.review_expires_at if creator else None
        if not valid or not encoded or creator is None or expires_at is None or expires_at <= now:
            raise HTTPException(401, "Invalid login or password")
        token = await issue(db, creator.id, request, expires_at=expires_at)
    cookie(response, COOKIE, token, max(1, int((expires_at - now).total_seconds())))


@router.post("/miniapp", status_code=204, dependencies=[Depends(same_origin)])
async def miniapp(payload: InitData, request: Request, response: Response) -> None:
    require_enabled()
    now = datetime.now(UTC)
    fresh = True
    try:
        identity, digest = validate_init_data(
            payload.init_data, telegram_settings().telegram_bot_token, int(now.timestamp())
        )
    except (ValueError, KeyError):
        # Old signed launch data may only confirm an already valid session.
        # It cannot issue, replace or extend a session.
        fresh = False
        try:
            identity, digest = validate_init_data(
                payload.init_data,
                telegram_settings().telegram_bot_token,
                int(now.timestamp()),
                max_age=SESSION_SECONDS,
            )
        except (ValueError, KeyError) as exc:
            raise HTTPException(401, "Invalid Telegram data") from exc
    async with sessions() as db, db.begin():
        current = read_cookie(request, COOKIE)
        matching = None
        if current:
            matching = await db.scalar(
                select(Creator.id)
                .join(CreatorSession)
                .where(
                    Creator.telegram_id == identity.id,
                    CreatorSession.token_hash == token_digest(current),
                    CreatorSession.expires_at > now,
                    CreatorSession.miniapp.is_(True),
                )
            )
        if not fresh:
            if matching is not None:
                return
            raise HTTPException(401, "Expired Telegram data")
        # The signed payload expires before its replay record; retention prunes it.
        result = await db.scalar(
            insert(InitReplay)
            .values(digest=digest, expires_at=now + timedelta(minutes=6))
            .on_conflict_do_nothing()
            .returning(InitReplay.digest)
        )
        if result is None:
            if matching is not None:
                return
            raise HTTPException(409, "Telegram data already used")
        creator_id = await upsert_creator(db, identity)
        token = await issue(db, creator_id, request, miniapp=True)
    cookie(response, COOKIE, token, SESSION_SECONDS)


@router.post("/challenge", dependencies=[Depends(same_origin)])
async def challenge(request: Request, response: Response) -> ChallengeView:
    require_enabled()
    now = datetime.now(UTC)
    code, browser = new_token(), new_token()
    async with sessions() as db, db.begin():
        # Retention handles expired challenges independently of this transaction.
        old = read_cookie(request, CHALLENGE)
        if old:
            await db.execute(
                delete(LoginChallenge).where(LoginChallenge.browser_hash == token_digest(old))
            )
        db.add(
            LoginChallenge(
                code_hash=token_digest(code),
                browser_hash=token_digest(browser),
                expires_at=now + timedelta(minutes=5),
            )
        )
    cookie(response, CHALLENGE, browser, 300)
    return ChallengeView(
        url=f"https://t.me/{telegram_settings().telegram_bot_username}?start=login_{code}"
    )


@router.post("/poll", dependencies=[Depends(same_origin)])
async def poll(request: Request, response: Response) -> PollView:
    require_enabled()
    browser = read_cookie(request, CHALLENGE)
    if not browser:
        return PollView(status="expired")
    async with sessions() as db, db.begin():
        query = select(LoginChallenge).where(LoginChallenge.browser_hash == token_digest(browser))
        initial = await db.scalar(query)
        if initial is None or initial.expires_at <= datetime.now(UTC):
            return PollView(status="expired")
        if initial.creator_id is None:
            return PollView(status="pending")
        # Account deletion takes the creator lock before cascading to challenges.
        # Match that order before issuing a session to prevent a lock cycle.
        creator = await db.scalar(
            select(Creator).where(Creator.id == initial.creator_id).with_for_update()
        )
        if creator is None:
            return PollView(status="expired")
        row = await db.scalar(query.with_for_update().execution_options(populate_existing=True))
        if row is None or row.expires_at <= datetime.now(UTC) or row.creator_id != creator.id:
            return PollView(status="expired")
        token = await issue(db, creator.id, request)
        await db.delete(row)
    cookie(response, COOKIE, token, SESSION_SECONDS)
    response.delete_cookie(CHALLENGE, path="/")
    return PollView(status="authenticated")


@router.get("/me")
async def me(request: Request) -> CreatorView:
    token = read_cookie(request, COOKIE)
    if not token:
        raise HTTPException(401, "Authentication required")
    async with sessions() as db:
        result = (
            await db.execute(
                select(Creator, CreatorSession.miniapp)
                .join(CreatorSession)
                .where(
                    CreatorSession.token_hash == token_digest(token),
                    CreatorSession.expires_at > datetime.now(UTC),
                )
            )
        ).one_or_none()
        if result is None:
            raise HTTPException(401, "Authentication required")
        creator, miniapp = result
        return CreatorView(
            id=creator.id,
            display_name=creator.display_name,
            username=creator.username,
            telegram_linked=creator.telegram_id is not None,
            miniapp=miniapp,
        )


class NotificationPreference(BaseModel):
    model_config = {"extra": "forbid"}
    enabled: bool


@router.get("/notifications")
async def notification_preference(
    owner: Annotated[CreatorView, Depends(me)],
) -> NotificationPreference:
    async with sessions() as db:
        value = await db.scalar(
            select(Creator.telegram_notifications).where(Creator.id == owner.id)
        )
        if value is None:
            raise HTTPException(401, "Authentication required")
        return NotificationPreference(enabled=value)


@router.put("/notifications", dependencies=[Depends(same_origin)])
async def update_notification_preference(
    payload: NotificationPreference, owner: Annotated[CreatorView, Depends(me)]
) -> NotificationPreference:
    async with sessions() as db, db.begin():
        row = await db.scalar(select(Creator).where(Creator.id == owner.id).with_for_update())
        if row is None:
            raise HTTPException(401, "Authentication required")
        if row.telegram_id is None and payload.enabled:
            raise HTTPException(409, "Telegram account required")
        row.telegram_notifications = payload.enabled
    return payload


@router.post("/logout", status_code=204, dependencies=[Depends(same_origin)])
async def logout(request: Request, response: Response) -> None:
    token = read_cookie(request, COOKIE)
    browser = read_cookie(request, CHALLENGE)
    async with sessions() as db, db.begin():
        if token:
            await db.execute(
                delete(CreatorSession).where(CreatorSession.token_hash == token_digest(token))
            )
        if browser:
            await db.execute(
                delete(LoginChallenge).where(LoginChallenge.browser_hash == token_digest(browser))
            )
    response.delete_cookie(
        COOKIE, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="strict"
    )
    response.delete_cookie(
        CHALLENGE, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="strict"
    )
