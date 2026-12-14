from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import delete, func, or_, select, text

from app.admin.audit import record
from app.admin.contracts import ManagementPassword
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.identity.models import Creator, CreatorSession
from app.invitations.models import Invitation
from app.payments.models import PaymentOrder

router = APIRouter(prefix="/api/admin", tags=["administration"])


class CreatorSummary(BaseModel):
    id: UUID
    display_name: str
    username: str | None
    review_login: str | None
    review_expires_at: datetime | None
    invitations: int
    orders: int
    active_sessions: int


class CreatorPage(BaseModel):
    items: list[CreatorSummary]
    total: int


@router.get("/creators")
async def creators(
    _: Actor,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
    creator_id: UUID | None = None,
    q: Annotated[str | None, Query(max_length=128)] = None,
) -> CreatorPage:
    async with sessions() as db:
        query = select(
            Creator.id,
            Creator.display_name,
            Creator.username,
            Creator.review_login,
            Creator.review_expires_at,
        )
        if creator_id is not None:
            query = query.where(Creator.id == creator_id)
        if q and (term := q.strip()):
            name = term.removeprefix("@")
            matches = [
                Creator.display_name.icontains(term, autoescape=True),
                Creator.username.icontains(name or term, autoescape=True),
                Creator.review_login.icontains(term, autoescape=True),
            ]
            try:
                matches.append(Creator.id == UUID(term))
            except ValueError:
                pass
            query = query.where(or_(*matches))
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = (
            (await db.execute(query.order_by(Creator.id).limit(limit).offset(offset)))
            .tuples()
            .all()
        )
        ids = [row[0] for row in rows]
        if not ids:
            return CreatorPage(total=total, items=[])
        invites = dict(
            (
                await db.execute(
                    select(Invitation.creator_id, func.count())
                    .where(Invitation.creator_id.in_(ids))
                    .group_by(Invitation.creator_id)
                )
            )
            .tuples()
            .all()
        )
        orders = dict(
            (
                await db.execute(
                    select(PaymentOrder.creator_id, func.count())
                    .where(PaymentOrder.creator_id.in_(ids))
                    .group_by(PaymentOrder.creator_id)
                )
            )
            .tuples()
            .all()
        )
        active = dict(
            (
                await db.execute(
                    select(CreatorSession.creator_id, func.count())
                    .where(
                        CreatorSession.creator_id.in_(ids),
                        CreatorSession.expires_at > datetime.now(UTC),
                    )
                    .group_by(CreatorSession.creator_id)
                )
            )
            .tuples()
            .all()
        )
    return CreatorPage(
        total=total,
        items=[
            CreatorSummary(
                id=id,
                display_name=display_name,
                username=username,
                review_login=login,
                review_expires_at=expires_at,
                invitations=invites.get(id, 0),
                orders=orders.get(id, 0),
                active_sessions=active.get(id, 0),
            )
            for id, display_name, username, login, expires_at in rows
        ],
    )


@router.post(
    "/creators/{creator_id}/revoke-sessions", status_code=204, dependencies=[Depends(same_origin)]
)
async def revoke_sessions(creator_id: UUID, actor: Actor) -> None:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        if await db.get(Creator, creator_id) is None:
            raise HTTPException(404, "Creator not found")
        await db.execute(delete(CreatorSession).where(CreatorSession.creator_id == creator_id))
        record(db, actor, "creator.sessions_revoked", str(creator_id))


class RevokedSessions(BaseModel):
    revoked: int


@router.post("/creators/revoke-sessions", dependencies=[Depends(same_origin)])
async def revoke_all_sessions(
    payload: ManagementPassword, actor: Actor, request: Request, response: Response
) -> RevokedSessions:
    from app.admin.installation import reauthenticate, verify_account

    verified = await reauthenticate(request, payload.current_password)
    if verified.id != actor.id:
        raise HTTPException(401, "Authentication changed")
    async with sessions() as db, db.begin():
        await verify_account(db, request, verified)
        # Serialize with inserts/deletes on the session table, not the creator
        # accounts or their financial data. Subsequent logins remain allowed.
        await db.execute(text("LOCK TABLE creator_sessions IN SHARE ROW EXCLUSIVE MODE"))
        removed = delete(CreatorSession).returning(CreatorSession.token_hash).cte("removed")
        count = await db.scalar(select(func.count()).select_from(removed)) or 0
        record(db, actor, "creator.all_sessions_revoked", "all", str(count))
    response.headers["Cache-Control"] = "no-store"
    return RevokedSessions(revoked=count)
