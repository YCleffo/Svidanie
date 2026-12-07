import asyncio
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from anyio import to_thread
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.admin.contracts import (
    AdminCreate,
    AdminEdit,
    AdminPage,
    AdminStatus,
    AdminView,
    AuditPage,
    AuditView,
    ManagementPassword,
    Overview,
    PasswordResetResult,
)
from app.admin.models import AuditEvent
from app.auth.contracts import AccountView
from app.auth.models import Account, Session
from app.auth.router import current_account, password_limiter, same_origin, sessions
from app.auth.security import hash_password, new_token
from app.branding.models import Branding
from app.core.telegram import make_bot

router = APIRouter(prefix="/api/admin", tags=["administration"])
Actor = Annotated[AccountView, Depends(current_account)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def account_view(account: Account) -> AdminView:
    return AdminView(
        id=account.id,
        login=account.login,
        active=account.active,
        locked_until=account.locked_until,
        telegram_linked=account.telegram_id is not None,
        must_change_password=account.password_reset_until is not None,
    )


async def verify_session(db: AsyncSession, actor: AccountView) -> None:
    if actor.session_hash is None:
        raise HTTPException(401, "Authentication required")
    valid = await db.scalar(
        select(Session.token_hash)
        .where(
            Session.token_hash == actor.session_hash,
            Session.account_id == actor.id,
            Session.expires_at > datetime.now(UTC),
        )
        .with_for_update()
    )
    if valid is None:
        raise HTTPException(401, "Authentication required")


async def verify_actor(db: AsyncSession, actor: AccountView) -> None:
    account = await db.scalar(select(Account).where(Account.id == actor.id).with_for_update())
    if (
        account is None
        or not account.active
        or account.role != "admin"
        or account.password_reset_until is not None
    ):
        raise HTTPException(403, "Access denied")
    await verify_session(db, actor)


@router.get("/overview")
async def overview(_: Actor) -> Overview:
    async with sessions() as db:
        accounts = await db.scalar(select(func.count()).select_from(Account)) or 0
        active = (
            await db.scalar(select(func.count()).select_from(Account).where(Account.active)) or 0
        )
        active_sessions = (
            await db.scalar(
                select(func.count())
                .select_from(Session)
                .join(Account)
                .where(Account.active, Session.expires_at > datetime.now(UTC))
            )
            or 0
        )
        audit = await db.scalar(select(func.count()).select_from(AuditEvent)) or 0
        revision = await db.scalar(select(Branding.revision).where(Branding.id == 1)) or 0
        return Overview(
            accounts=accounts,
            active_accounts=active,
            active_sessions=active_sessions,
            audit_events=audit,
            branding_revision=revision,
        )


@router.get("/accounts")
async def accounts(_: Actor, limit: Limit = 30, offset: Offset = 0) -> AdminPage:
    async with sessions() as db:
        total = await db.scalar(select(func.count()).select_from(Account)) or 0
        rows = await db.scalars(
            select(Account).order_by(Account.login, Account.id).limit(limit).offset(offset)
        )
        return AdminPage(items=[account_view(row) for row in rows], total=total)


@router.post("/accounts", status_code=201, dependencies=[Depends(same_origin)])
async def create_account(payload: AdminCreate, actor: Actor) -> AdminView:
    encoded = await to_thread.run_sync(hash_password, payload.password, limiter=password_limiter)
    try:
        async with sessions() as db, db.begin():
            await verify_actor(db, actor)
            account = Account(login=payload.login, password_hash=encoded, role="admin")
            db.add(account)
            await db.flush()
            record(db, actor, "account.created", str(account.id), account.login)
            return account_view(account)
    except IntegrityError as exc:
        raise HTTPException(409, "Login already exists") from exc


@router.patch("/accounts/{account_id}", dependencies=[Depends(same_origin)])
async def change_status(
    account_id: UUID, payload: AdminStatus, actor: Actor, request: Request
) -> AdminView:
    if account_id == actor.id:
        raise HTTPException(409, "Cannot change own account status")
    verified = await management_auth(request, payload, actor)
    async with sessions() as db, db.begin():
        # Consistent row lock order prevents mutually concurrent deactivation.
        rows = await db.scalars(
            select(Account)
            .where(Account.id.in_([actor.id, account_id]))
            .order_by(Account.id)
            .with_for_update()
        )
        accounts_by_id = {row.id: row for row in rows}
        admin = accounts_by_id.get(actor.id)
        if (
            admin is None
            or not admin.active
            or admin.role != "admin"
            or admin.password_reset_until is not None
            or admin.password_hash != verified
        ):
            raise HTTPException(403, "Access denied")
        await verify_session(db, actor)
        account = accounts_by_id.get(account_id)
        if account is None:
            raise HTTPException(404, "Account not found")
        if account.active != payload.active:
            account.active = payload.active
            account.failed_attempts = 0
            account.locked_until = None
            if not payload.active:
                await db.execute(delete(Session).where(Session.account_id == account.id))
            record(
                db,
                actor,
                "account.enabled" if payload.active else "account.disabled",
                str(account.id),
                account.login,
            )
        return account_view(account)


async def management_auth(request: Request, payload: ManagementPassword, actor: AccountView) -> str:
    from app.admin.installation import reauthenticate

    verified = await reauthenticate(request, payload.current_password)
    if verified.id != actor.id:
        raise HTTPException(401, "Authentication changed")
    return verified.password_hash


async def lock_other_account(
    db: AsyncSession,
    actor: AccountView,
    account_id: UUID,
    verified: str,
    *,
    allow_self: bool = False,
) -> Account:
    if account_id == actor.id and not allow_self:
        raise HTTPException(409, "Cannot manage own account")
    rows = await db.scalars(
        select(Account)
        .where(Account.id.in_([actor.id, account_id]))
        .order_by(Account.id)
        .with_for_update()
    )
    accounts_by_id = {row.id: row for row in rows}
    admin = accounts_by_id.get(actor.id)
    if (
        admin is None
        or not admin.active
        or admin.role != "admin"
        or admin.password_reset_until is not None
        or admin.password_hash != verified
    ):
        raise HTTPException(403, "Access denied")
    await verify_session(db, actor)
    account = accounts_by_id.get(account_id)
    if account is None:
        raise HTTPException(404, "Account not found")
    return account


@router.put("/accounts/{account_id}", dependencies=[Depends(same_origin)])
async def edit_account(
    account_id: UUID, payload: AdminEdit, actor: Actor, request: Request
) -> AdminView:
    verified = await management_auth(request, payload, actor)
    try:
        async with sessions() as db, db.begin():
            account = await lock_other_account(db, actor, account_id, verified, allow_self=True)
            if account.login != payload.login:
                account.login = payload.login
                account.failed_attempts = 0
                account.locked_until = None
                await db.execute(delete(Session).where(Session.account_id == account.id))
                record(db, actor, "account.updated", str(account.id), account.login)
                await db.flush()
            return account_view(account)
    except IntegrityError as exc:
        raise HTTPException(409, "Login already exists") from exc


@router.delete("/accounts/{account_id}", status_code=204, dependencies=[Depends(same_origin)])
async def delete_account(
    account_id: UUID, payload: ManagementPassword, actor: Actor, request: Request
) -> None:
    verified = await management_auth(request, payload, actor)
    async with sessions() as db, db.begin():
        account = await lock_other_account(db, actor, account_id, verified)
        record(db, actor, "account.deleted", str(account.id), account.login)
        await db.delete(account)


@router.post("/accounts/{account_id}/reset-password", dependencies=[Depends(same_origin)])
async def reset_password(
    account_id: UUID,
    payload: ManagementPassword,
    actor: Actor,
    request: Request,
    response: Response,
) -> PasswordResetResult:
    verified = await management_auth(request, payload, actor)
    temporary = new_token()
    encoded = await to_thread.run_sync(hash_password, temporary, limiter=password_limiter)
    expires = datetime.now(UTC) + timedelta(hours=24)
    async with sessions() as db, db.begin():
        account = await lock_other_account(db, actor, account_id, verified)
        if not account.active:
            raise HTTPException(409, "Account disabled")
        account.password_hash = encoded
        account.password_reset_until = expires
        account.failed_attempts = 0
        account.locked_until = None
        await db.execute(delete(Session).where(Session.account_id == account.id))
        delivery = "screen"
        if account.telegram_id is not None:
            try:
                async with asyncio.timeout(10), make_bot() as bot:
                    await bot.send_message(
                        account.telegram_id,
                        "\u0421\u0431\u0440\u043e\u0441 \u043f\u0430\u0440\u043e\u043b\u044f \u0430\u0434\u043c\u0438\u043d\u0438\u0441\u0442\u0440\u0430\u0442\u043e\u0440\u0430.\n\u041b\u043e\u0433\u0438\u043d: "
                        + account.login
                        + "\n\u0412\u0440\u0435\u043c\u0435\u043d\u043d\u044b\u0439 \u043f\u0430\u0440\u043e\u043b\u044c (24 \u0447\u0430\u0441\u0430): "
                        + temporary
                        + "\n\u0412\u043e\u0439\u0434\u0438\u0442\u0435 \u043d\u0430 \u0441\u0430\u0439\u0442 \u0438 \u0443\u0441\u0442\u0430\u043d\u043e\u0432\u0438\u0442\u0435 \u043d\u043e\u0432\u044b\u0439 \u043f\u0430\u0440\u043e\u043b\u044c.",
                        protect_content=True,
                    )
            except Exception:
                raise HTTPException(503, "Telegram delivery failed; password unchanged") from None
            delivery = "telegram"
        record(db, actor, "account.password_reset", str(account.id), delivery)
    response.headers["Cache-Control"] = "no-store"
    return PasswordResetResult(
        delivery=delivery,
        temporary_password=temporary if delivery == "screen" else None,
        expires_at=expires,
    )


@router.get("/audit")
async def audit(_: Actor, limit: Limit = 30, offset: Offset = 0) -> AuditPage:
    async with sessions() as db:
        total = await db.scalar(select(func.count()).select_from(AuditEvent)) or 0
        rows = await db.scalars(
            select(AuditEvent)
            .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return AuditPage(
            items=[
                AuditView(
                    id=row.id,
                    actor_login=row.actor_login,
                    action=row.action,
                    target=row.target,
                    detail=row.detail,
                    created_at=row.created_at,
                )
                for row in rows
            ],
            total=total,
        )
