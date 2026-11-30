from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select

from app.auth.router import same_origin, sessions
from app.auth.security import token_digest
from app.config import settings
from app.identity.models import Creator, CreatorSession
from app.identity.router import CHALLENGE, COOKIE, CreatorView, me, read_cookie
from app.invitations.models import Invitation
from app.media.models import MediaAsset
from app.payments.models import PaymentOrder

router = APIRouter(prefix="/api/identity", tags=["privacy"])
Owner = Annotated[CreatorView, Depends(me)]


class DeleteAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal["DELETE"]


@router.delete("/account", status_code=204, dependencies=[Depends(same_origin)])
async def delete_account(
    payload: DeleteAccount, owner: Owner, request: Request, response: Response
) -> None:
    # Lock creator -> invitations -> media, matching draft creation and upload.
    # Checkout and reconciliation lock invitations before orders.
    if payload.confirm != "DELETE":
        raise HTTPException(422, "Confirmation required")
    token = read_cookie(request, COOKIE)
    if token is None:
        raise HTTPException(401, "Authentication required")
    async with sessions() as db, db.begin():
        creator = await db.scalar(select(Creator).where(Creator.id == owner.id).with_for_update())
        if creator is None:
            raise HTTPException(401, "Authentication required")
        valid = await db.scalar(
            select(CreatorSession.token_hash).where(
                CreatorSession.creator_id == owner.id,
                CreatorSession.token_hash == token_digest(token),
                CreatorSession.expires_at > datetime.now(UTC),
            )
        )
        if valid is None:
            raise HTTPException(401, "Authentication required")
        await db.execute(
            select(Invitation.id)
            .where(Invitation.creator_id == owner.id)
            .order_by(Invitation.id)
            .with_for_update()
        )
        unsettled = await db.scalar(
            select(PaymentOrder.id)
            .where(
                PaymentOrder.creator_id == owner.id,
                PaymentOrder.status.in_(("creating", "pending", "review")),
            )
            .limit(1)
        )
        if unsettled is not None:
            raise HTTPException(409, "Resolve outstanding payments before deleting the account")
        # Financial records intentionally contain no foreign key to the creator.
        # Keep order and journal IDs for reconciliation, remove the Telegram identity,
        # invitations, replies, PINs, challenges, sessions and media metadata.
        assets = list(
            await db.scalars(
                select(MediaAsset.id)
                .where(MediaAsset.creator_id == owner.id)
                .order_by(MediaAsset.id)
                .with_for_update()
            )
        )
        await db.execute(delete(Invitation).where(Invitation.creator_id == owner.id))
        await db.flush()
        await db.delete(creator)
    # Orphan-file cleanup retries if a filesystem error interrupts removal.
    for asset_id in assets:
        try:
            (Path(settings.media_root) / asset_id.hex).unlink(missing_ok=True)
        except OSError:
            continue
    for name in (COOKIE, CHALLENGE):
        response.delete_cookie(
            name, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="strict"
        )
