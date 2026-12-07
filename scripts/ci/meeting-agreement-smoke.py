"""Integration regression of agreement on the disposable synthetic database."""

import asyncio
from collections.abc import Awaitable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from sqlalchemy import func, select

from app.auth.router import sessions
from app.auth.security import new_token
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.identity.telegram_notifications import TelegramNotification
from app.invitations.contracts import (
    InvitationCreate,
    MeetingAction,
    MeetingDetails,
    RecipientReply,
)
from app.invitations.meeting import (
    get_owner_meeting,
    get_recipient_meeting,
    owner_meeting,
    recipient_meeting,
)
from app.invitations.models import Invitation
from app.invitations.router import create, duplicate, recipient, reply


async def expect_status(operation: Awaitable[object], status: int) -> None:
    try:
        await operation
    except HTTPException as error:
        assert error.status_code == status, (error.status_code, status)
    else:
        raise AssertionError(f"Expected HTTP {status}")


async def main() -> None:
    assert settings.deployment_mode == "local"
    assert settings.payment_mode == "mock" and settings.payment_test_guard == "isolated-ci-only"
    owner_id, other_id = uuid4(), uuid4()
    async with sessions() as db, db.begin():
        for ident in (owner_id, other_id):
            db.add(
                Creator(
                    id=ident, telegram_id=int(ident.hex[:13], 16), display_name="Agreement fixture"
                )
            )
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
        version = template.published_version
    owner = CreatorView(id=owner_id, display_name="Agreement fixture", username=None)
    other = CreatorView(id=other_id, display_name="Other fixture", username=None)
    req = Request({"type": "http", "headers": []})

    async def card(negotiate: bool) -> tuple[UUID, str]:
        row = await create(
            InvitationCreate.model_validate(
                {
                    "template_id": "meeting",
                    "template_version": version,
                    "content": {
                        "recipient": "Fixture",
                        "message": "Meeting",
                        "theme": "rose",
                        "scenario": {
                            "meeting": {
                                "negotiate": negotiate,
                                "date_options": ["2027-01-10", "2027-01-11"],
                                "time_options": ["12:00", "18:30"],
                            }
                        },
                    },
                }
            ),
            owner,
        )
        token = new_token()
        async with sessions() as db, db.begin():
            invitation = await db.get(Invitation, row.id)
            assert invitation is not None
            invitation.status = "published"
            invitation.token = token
            invitation.expires_at = datetime.now(UTC) + timedelta(days=2)
        return row.id, token

    ident, token = await card(True)
    initial_reply = RecipientReply(
        decision="accepted", answers={"date": "2027-01-10", "time": "18:30", "place": "Cafe"}
    )
    await expect_status(get_owner_meeting(ident, owner), 404)
    await reply(token, initial_reply, req)
    first = await get_owner_meeting(ident, owner)
    assert first.version == 1 and first.status == "pending" and first.proposer == "recipient"
    assert first == await get_recipient_meeting(token, req)
    assert (await recipient(token, req)).meeting_agreement == first
    await expect_status(get_owner_meeting(ident, other), 404)
    await expect_status(
        recipient_meeting(token, MeetingAction(version=1, action="confirm"), req), 409
    )
    counter = MeetingAction(
        version=1,
        action="propose",
        details=MeetingDetails(date="2027-01-11", time="12:00", place="Park"),
    )
    second = await owner_meeting(ident, counter, owner)
    assert second.proposer == "author" and second.version == 2
    await expect_status(
        owner_meeting(ident, MeetingAction(version=2, action="confirm"), owner), 409
    )
    await expect_status(
        recipient_meeting(token, MeetingAction(version=1, action="confirm"), req), 409
    )

    confirm = MeetingAction(version=2, action="confirm")
    results = await asyncio.gather(
        recipient_meeting(token, confirm, req),
        recipient_meeting(token, confirm, req),
        return_exceptions=True,
    )
    successes = [result for result in results if not isinstance(result, BaseException)]
    failures = [result for result in results if isinstance(result, HTTPException)]
    assert len(successes) == len(failures) == 1 and failures[0].status_code == 409
    final = await get_owner_meeting(ident, owner)
    assert final.status == "confirmed" and final.version == 3 and final.details == second.details

    async with sessions() as db:
        row = await db.get(Invitation, ident)
        assert row is not None and RecipientReply.model_validate(row.response) == initial_reply
        assert (
            await db.scalar(
                select(func.count())
                .select_from(TelegramNotification)
                .where(
                    TelegramNotification.invitation_id == ident,
                    TelegramNotification.kind == "meeting_confirmed",
                )
            )
            == 1
        )

    clone = await duplicate(ident, owner, uuid4())
    assert (
        clone.meeting_agreement is None
        and clone.response is None
        and clone.content.scenario.meeting is not None
    )
    assert clone.content.scenario.meeting.negotiate
    cancelled = await owner_meeting(ident, MeetingAction(version=3, action="cancel"), owner)
    assert cancelled.status == "cancelled"
    await expect_status(
        recipient_meeting(token, MeetingAction(version=4, action="confirm"), req), 409
    )

    async with sessions() as db, db.begin():
        row = await db.get(Invitation, ident)
        assert row is not None
        row.opens_at = datetime.now(UTC) + timedelta(hours=1)
    await expect_status(get_recipient_meeting(token, req), 423)
    async with sessions() as db, db.begin():
        row = await db.get(Invitation, ident)
        assert row is not None
        row.opens_at = None
        row.status = "revoked"
    await expect_status(get_recipient_meeting(token, req), 404)
    await expect_status(get_owner_meeting(ident, owner), 409)

    legacy, legacy_token = await card(False)
    await reply(legacy_token, initial_reply, req)
    await expect_status(get_owner_meeting(legacy, owner), 404)
    await engine.dispose()
    print(
        "R3_MEETING_PASS: initial reply, counterproposal, version conflict, concurrent confirmation, cancellation, access, copy, legacy"
    )


if __name__ == "__main__":
    asyncio.run(main())
