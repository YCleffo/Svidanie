"""Versioned, two-sided meeting agreement for opt-in invitations."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import same_origin, sessions
from app.identity.router import CreatorView, me
from app.identity.telegram_notifications import enqueue
from app.invitations.contracts import MeetingAction, MeetingAgreement
from app.invitations.models import Invitation
from app.invitations.router import Token, public

router = APIRouter(prefix="/api", tags=["invitations"])
Owner = Annotated[CreatorView, Depends(me)]
Side = Literal["author", "recipient"]


def read_agreement(row: Invitation) -> MeetingAgreement:
    if row.meeting_agreement is None:
        raise HTTPException(404, "Meeting agreement unavailable")
    return MeetingAgreement.model_validate(row.meeting_agreement)


def change(
    current: MeetingAgreement, payload: MeetingAction, side: Side, now: datetime
) -> MeetingAgreement:
    if current.version != payload.version:
        raise HTTPException(409, "Stale meeting version")
    if current.status == "cancelled":
        raise HTTPException(409, "Meeting cancelled")
    if current.status == "confirmed" and payload.action != "cancel":
        raise HTTPException(409, "Meeting already confirmed")
    status = current.status
    details = current.details
    proposer = current.proposer
    if payload.action == "cancel":
        status = "cancelled"
    elif payload.action == "confirm":
        if proposer == side or not details.complete(current.fields):
            raise HTTPException(409, "Only the other party can confirm complete details")
        status = "confirmed"
    elif payload.action == "propose":
        assert payload.details is not None
        if current.version >= 50:
            raise HTTPException(409, "Meeting proposal limit reached")
        if not payload.details.allowed(current.fields) or not payload.details.complete(
            current.fields
        ):
            raise HTTPException(422, "Complete the selected meeting fields")
        if payload.details == details:
            raise HTTPException(409, "Details unchanged")
        status = "pending"
        details, proposer = payload.details, side
    return MeetingAgreement(
        version=current.version + 1,
        status=status,
        proposer=proposer,
        fields=current.fields,
        details=details,
        updated_at=now,
    )


async def owner_row(
    db: AsyncSession, invitation_id: UUID, owner: CreatorView, lock: bool = False
) -> Invitation:
    query = select(Invitation).where(
        Invitation.id == invitation_id, Invitation.creator_id == owner.id
    )
    row = await db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Invitation not found")
    if row.status != "published" or not row.expires_at or row.expires_at <= datetime.now(UTC):
        raise HTTPException(409, "Invitation unavailable")
    return row


@router.get("/invitations/{invitation_id}/meeting")
async def get_owner_meeting(invitation_id: UUID, owner: Owner) -> MeetingAgreement:
    async with sessions() as db:
        return read_agreement(await owner_row(db, invitation_id, owner))


@router.post("/invitations/{invitation_id}/meeting", dependencies=[Depends(same_origin)])
async def owner_meeting(
    invitation_id: UUID, payload: MeetingAction, owner: Owner
) -> MeetingAgreement:
    async with sessions() as db, db.begin():
        row = await owner_row(db, invitation_id, owner, True)
        result = change(read_agreement(row), payload, "author", datetime.now(UTC))
        row.meeting_agreement = result.model_dump(mode="json")
        return result


@router.get("/public/invitations/{token}/meeting")
async def get_recipient_meeting(token: Token, request: Request) -> MeetingAgreement:
    async with sessions() as db:
        return read_agreement(await public(db, token, request))


@router.post("/public/invitations/{token}/meeting", dependencies=[Depends(same_origin)])
async def recipient_meeting(
    token: Token, payload: MeetingAction, request: Request
) -> MeetingAgreement:
    async with sessions() as db, db.begin():
        row = await public(db, token, request, True)
        result = change(read_agreement(row), payload, "recipient", datetime.now(UTC))
        row.meeting_agreement = result.model_dump(mode="json")
        kind = {
            "propose": "meeting_proposal",
            "confirm": "meeting_confirmed",
            "cancel": "meeting_cancelled",
        }[payload.action]
        await enqueue(
            db, row.creator_id, f"meeting:{row.id}:{result.version}", kind, invitation_id=row.id
        )
        return result
