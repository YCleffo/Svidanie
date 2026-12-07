from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from anyio import to_thread
from fastapi import APIRouter, Depends, HTTPException, Query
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
    Overview,
)
from app.admin.models import AuditEvent
from app.auth.contracts import AccountView
from app.auth.models import Account, Session
from app.auth.router import current_account, password_limiter, same_origin, sessions
from app.auth.security import hash_password
from app.branding.models import Branding

router = APIRouter(prefix="/api/admin", tags=["administration"])
Actor = Annotated[AccountView, Depends(current_account)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def account_view(account: Account) -> AdminView:
    return AdminView(
        id=account.id, login=account.login, active=account.active, locked_until=account.locked_until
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
    if account is None or not account.active or account.role != "admin":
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
async def change_status(account_id: UUID, payload: AdminStatus, actor: Actor) -> AdminView:
    if account_id == actor.id:
        raise HTTPException(409, "Cannot change own account status")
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
        if admin is None or not admin.active or admin.role != "admin":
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


async def lock_other_account(db: AsyncSession, actor: AccountView, account_id: UUID) -> Account:
    if account_id == actor.id:
        raise HTTPException(409, "Cannot manage own account")
    rows = await db.scalars(
        select(Account)
        .where(Account.id.in_([actor.id, account_id]))
        .order_by(Account.id)
        .with_for_update()
    )
    accounts_by_id = {row.id: row for row in rows}
    admin = accounts_by_id.get(actor.id)
    if admin is None or not admin.active or admin.role != "admin":
        raise HTTPException(403, "Access denied")
    await verify_session(db, actor)
    account = accounts_by_id.get(account_id)
    if account is None:
        raise HTTPException(404, "Account not found")
    return account


@router.put("/accounts/{account_id}", dependencies=[Depends(same_origin)])
async def edit_account(account_id: UUID, payload: AdminEdit, actor: Actor) -> AdminView:
    if account_id == actor.id:
        raise HTTPException(409, "Cannot manage own account")
    encoded = None
    if payload.password is not None:
        encoded = await to_thread.run_sync(
            hash_password, payload.password, limiter=password_limiter
        )
    try:
        async with sessions() as db, db.begin():
            account = await lock_other_account(db, actor, account_id)
            if account.login != payload.login or encoded is not None:
                account.login = payload.login
                if encoded is not None:
                    account.password_hash = encoded
                account.failed_attempts = 0
                account.locked_until = None
                await db.execute(delete(Session).where(Session.account_id == account.id))
                record(db, actor, "account.updated", str(account.id), account.login)
                await db.flush()
            return account_view(account)
    except IntegrityError as exc:
        raise HTTPException(409, "Login already exists") from exc


@router.delete("/accounts/{account_id}", status_code=204, dependencies=[Depends(same_origin)])
async def delete_account(account_id: UUID, actor: Actor) -> None:
    async with sessions() as db, db.begin():
        account = await lock_other_account(db, actor, account_id)
        record(db, actor, "account.deleted", str(account.id), account.login)
        await db.delete(account)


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
