from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import delete, func, select

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.identity.models import Creator, CreatorSession
from app.invitations.models import Invitation
from app.payments.models import PaymentOrder

router = APIRouter(prefix="/api/admin", tags=["administration"])


class CreatorSummary(BaseModel):
    id: UUID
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
) -> CreatorPage:
    async with sessions() as db:
        query = select(Creator.id)
        if creator_id is not None:
            query = query.where(Creator.id == creator_id)
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        ids = list(await db.scalars(query.order_by(Creator.id).limit(limit).offset(offset)))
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
                invitations=invites.get(id, 0),
                orders=orders.get(id, 0),
                active_sessions=active.get(id, 0),
            )
            for id in ids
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
