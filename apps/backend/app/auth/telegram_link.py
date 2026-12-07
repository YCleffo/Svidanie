from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.auth.contracts import LoginRequest
from app.auth.models import Account, AdminTelegramChallenge, Session
from app.auth.router import COOKIE, check_login, same_origin, sessions, view
from app.auth.security import new_token, token_digest
from app.core.installation import telegram_settings
from app.identity.router import enabled
from app.identity.security import TelegramIdentity

router = APIRouter(prefix="/api/auth/telegram", tags=["auth"])
TTL = 300


class PasswordInput(BaseModel):
    model_config = {"extra": "forbid"}
    password: str = Field(min_length=1, max_length=128)


class ChallengeInput(BaseModel):
    model_config = {"extra": "forbid"}
    request_id: UUID


class LinkStatus(BaseModel):
    available: bool
    telegram_id: int | None = None
    username: str | None = None
    request_id: UUID | None = None
    status: Literal["idle", "pending", "confirmed"] = "idle"
    candidate_id: int | None = None
    candidate_username: str | None = None
    expires_at: datetime | None = None


class ChallengeCreated(BaseModel):
    url: str
    request_id: UUID
    expires_in: int = TTL


async def locked_account(
    db: AsyncSession, request: Request, *, allow_reset: bool = False
) -> tuple[Account, Session]:
    raw = request.cookies.get(COOKIE)
    if not raw or len(raw) > 128:
        raise HTTPException(401, "Authentication required")
    digest = token_digest(raw)
    account_id = await db.scalar(select(Session.account_id).where(Session.token_hash == digest))
    if account_id is None:
        raise HTTPException(401, "Authentication required")
    account = await db.scalar(select(Account).where(Account.id == account_id).with_for_update())
    session = await db.scalar(select(Session).where(Session.token_hash == digest).with_for_update())
    if account is None or session is None or session.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "Authentication required")
    view(account)
    if account.password_reset_until is not None:
        if account.password_reset_until <= datetime.now(UTC):
            raise HTTPException(401, "Temporary password expired")
        if not allow_reset:
            raise HTTPException(403, "Password change required")
    return account, session


async def pending(
    db: AsyncSession, account: Account, session: Session
) -> AdminTelegramChallenge | None:
    return await db.scalar(
        select(AdminTelegramChallenge)
        .where(
            AdminTelegramChallenge.account_id == account.id,
            AdminTelegramChallenge.session_hash == session.token_hash,
            AdminTelegramChallenge.expires_at > datetime.now(UTC),
        )
        .with_for_update()
    )


def status_view(account: Account, row: AdminTelegramChallenge | None = None) -> LinkStatus:
    result = LinkStatus(
        available=enabled(), telegram_id=account.telegram_id, username=account.telegram_username
    )
    if row is not None:
        result.request_id = row.id
        result.status = "confirmed" if row.candidate_id is not None else "pending"
        result.candidate_id = row.candidate_id
        result.candidate_username = row.candidate_username
        result.expires_at = row.expires_at
    return result


@router.get("")
async def status(request: Request, response: Response) -> LinkStatus:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        account, session = await locked_account(db, request)
        return status_view(account, await pending(db, account, session))


@router.post("/challenge", dependencies=[Depends(same_origin)])
async def challenge(
    payload: PasswordInput, request: Request, response: Response
) -> ChallengeCreated:
    if not enabled():
        raise HTTPException(503, "Telegram unavailable")
    code = new_token()
    request_id = uuid4()
    async with sessions() as db, db.begin():
        account, session = await locked_account(db, request)
        verified = await check_login(
            db, LoginRequest(login=account.login, password=payload.password)
        )
        if verified is not None:
            await db.execute(
                delete(AdminTelegramChallenge).where(
                    AdminTelegramChallenge.account_id == account.id
                )
            )
            db.add(
                AdminTelegramChallenge(
                    id=request_id,
                    account_id=account.id,
                    session_hash=session.token_hash,
                    code_hash=token_digest(code),
                    expires_at=datetime.now(UTC) + timedelta(seconds=TTL),
                )
            )
    if verified is None:
        raise HTTPException(401, "Invalid credentials")
    response.headers["Cache-Control"] = "no-store"
    return ChallengeCreated(
        url=f"https://t.me/{telegram_settings().telegram_bot_username}?start=adm_{code}",
        request_id=request_id,
    )


async def confirm_from_bot(code: str, identity: TelegramIdentity) -> bool:
    if not enabled():
        return False
    async with sessions() as db, db.begin():
        row = await db.scalar(
            select(AdminTelegramChallenge)
            .where(AdminTelegramChallenge.code_hash == token_digest(code))
            .with_for_update()
        )
        if row is None or row.expires_at <= datetime.now(UTC) or row.candidate_id is not None:
            return False
        row.candidate_id = identity.id
        row.candidate_username = identity.username
        return True


@router.post("/confirm", dependencies=[Depends(same_origin)])
async def confirm(payload: ChallengeInput, request: Request, response: Response) -> LinkStatus:
    if not enabled():
        raise HTTPException(503, "Telegram unavailable")
    try:
        async with sessions() as db, db.begin():
            account, session = await locked_account(db, request)
            row = await pending(db, account, session)
            if row is None or row.id != payload.request_id or row.candidate_id is None:
                raise HTTPException(409, "Challenge unavailable")
            action = (
                "account.telegram.relinked"
                if account.telegram_id is not None
                else "account.telegram.linked"
            )
            account.telegram_id = row.candidate_id
            account.telegram_username = row.candidate_username
            await db.delete(row)
            record(db, view(account), action, str(account.id))
            await db.flush()
            result = status_view(account)
    except IntegrityError as exc:
        raise HTTPException(409, "Telegram already linked") from exc
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/cancel", status_code=204, dependencies=[Depends(same_origin)])
async def cancel(payload: ChallengeInput, request: Request) -> None:
    async with sessions() as db, db.begin():
        account, session = await locked_account(db, request)
        row = await pending(db, account, session)
        if row is not None and row.id == payload.request_id:
            await db.delete(row)


@router.post("/unlink", dependencies=[Depends(same_origin)])
async def unlink(payload: PasswordInput, request: Request, response: Response) -> LinkStatus:
    async with sessions() as db, db.begin():
        account, _ = await locked_account(db, request)
        verified = await check_login(
            db, LoginRequest(login=account.login, password=payload.password)
        )
        if verified is not None:
            await db.execute(
                delete(AdminTelegramChallenge).where(
                    AdminTelegramChallenge.account_id == account.id
                )
            )
            if account.telegram_id is not None:
                account.telegram_id = None
                account.telegram_username = None
                record(db, view(account), "account.telegram.unlinked", str(account.id))
            result = status_view(account)
        else:
            result = None
    if result is None:
        raise HTTPException(401, "Invalid credentials")
    response.headers["Cache-Control"] = "no-store"
    return result
