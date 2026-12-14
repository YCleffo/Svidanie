from datetime import UTC, datetime, timedelta
from typing import Annotated

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth.contracts import AccountView, LoginRequest, PasswordChange
from app.auth.models import Account, Session
from app.auth.security import DUMMY_HASH, hash_password, new_token, token_digest, verify_password
from app.config import settings
from app.db import engine

router = APIRouter(prefix="/api/auth", tags=["auth"])
sessions = async_sessionmaker(engine, expire_on_commit=False)
COOKIE = "platform_session"
password_limiter = CapacityLimiter(4)


async def same_origin(request: Request) -> None:
    allowed = {value.strip() for value in settings.auth_origins.split(",") if value.strip()}
    if request.headers.get("origin") not in allowed:
        raise HTTPException(403, "Origin not allowed")


def view(account: Account) -> AccountView:
    if not account.active or account.role != "admin":
        raise HTTPException(403, "Access denied")
    return AccountView(
        id=account.id,
        login=account.login,
        role="admin",
        must_change_password=account.password_reset_until is not None,
    )


async def session_account(request: Request) -> AccountView:
    token = request.cookies.get(COOKIE)
    if not token or len(token) > 128:
        raise HTTPException(401, "Authentication required")
    async with sessions() as db:
        account = await db.scalar(
            select(Account)
            .join(Session, Session.account_id == Account.id)
            .where(
                Session.token_hash == token_digest(token), Session.expires_at > datetime.now(UTC)
            )
        )
        if account is None:
            raise HTTPException(401, "Authentication required")
        if (
            account.password_reset_until is not None
            and account.password_reset_until <= datetime.now(UTC)
        ):
            raise HTTPException(401, "Temporary password expired")
        result = view(account)
        result.bind_session(token_digest(token))
        return result


async def current_account(request: Request) -> AccountView:
    account = await session_account(request)
    if account.must_change_password:
        raise HTTPException(403, "Password change required")
    return account


async def check_login(db: AsyncSession, payload: LoginRequest) -> Account | None:
    now = datetime.now(UTC)
    account = await db.scalar(
        select(Account).where(Account.login == payload.login.strip().casefold()).with_for_update()
    )
    if account is None:
        await to_thread.run_sync(
            verify_password, payload.password, DUMMY_HASH, limiter=password_limiter
        )
        return None
    if account.locked_until and account.locked_until > now:
        await to_thread.run_sync(
            verify_password, payload.password, DUMMY_HASH, limiter=password_limiter
        )
        return None
    valid = await to_thread.run_sync(
        verify_password, payload.password, account.password_hash, limiter=password_limiter
    )
    if (
        not valid
        or not account.active
        or account.role != "admin"
        or (account.password_reset_until is not None and account.password_reset_until <= now)
    ):
        account.failed_attempts += 1
        if account.failed_attempts >= 5:
            account.locked_until = now + timedelta(minutes=15)
            account.failed_attempts = 0
        return None
    account.failed_attempts = 0
    account.locked_until = None
    return account


@router.post("/login", dependencies=[Depends(same_origin)])
async def login(payload: LoginRequest, request: Request, response: Response) -> AccountView:
    token = new_token()
    async with sessions() as db, db.begin():
        account = await check_login(db, payload)
        if account is not None:
            now = datetime.now(UTC)
            # Expired rows are handled by the periodic retention worker.
            old = request.cookies.get(COOKIE)
            if old and len(old) <= 128:
                await db.execute(delete(Session).where(Session.token_hash == token_digest(old)))
            db.add(
                Session(
                    token_hash=token_digest(token),
                    account_id=account.id,
                    expires_at=min(now + timedelta(hours=12), account.password_reset_until)
                    if account.password_reset_until is not None
                    else now + timedelta(hours=12),
                )
            )
    if account is None:
        raise HTTPException(401, "Invalid credentials")
    response.set_cookie(
        COOKIE,
        token,
        max_age=12 * 3600,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="strict",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return view(account)


@router.get("/me")
async def me(
    account: Annotated[AccountView, Depends(session_account)], response: Response
) -> AccountView:
    response.headers["Cache-Control"] = "no-store"
    return account


@router.get("/session")
async def login_session(request: Request, response: Response) -> AccountView | None:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await session_account(request)
    except HTTPException as exc:
        if exc.status_code in {401, 403}:
            return None
        raise


@router.post("/change-password", dependencies=[Depends(same_origin)])
async def change_password(
    payload: PasswordChange, request: Request, response: Response
) -> AccountView:
    from app.admin.audit import record
    from app.auth.telegram_link import locked_account

    if payload.current_password == payload.new_password:
        raise HTTPException(422, "Choose a different password")
    changed = None
    async with sessions() as db, db.begin():
        account, _ = await locked_account(db, request, allow_reset=True)
        verified = await check_login(
            db, LoginRequest(login=account.login, password=payload.current_password)
        )
        if verified is not None:
            account.password_hash = await to_thread.run_sync(
                hash_password, payload.new_password, limiter=password_limiter
            )
            account.password_reset_until = None
            await db.execute(delete(Session).where(Session.account_id == account.id))
            changed = view(account)
            record(db, changed, "account.password_changed", str(account.id))
    if changed is None:
        raise HTTPException(401, "Invalid credentials")
    response.delete_cookie(
        COOKIE, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="strict"
    )
    response.headers["Cache-Control"] = "no-store"
    return changed


@router.post("/logout", status_code=204, dependencies=[Depends(same_origin)])
async def logout(request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token and len(token) <= 128:
        async with sessions() as db, db.begin():
            await db.execute(delete(Session).where(Session.token_hash == token_digest(token)))
    response.delete_cookie(
        COOKIE, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="strict"
    )
    response.headers["Cache-Control"] = "no-store"
