"""Meeting reminders: time conversion and invalidation after cancellation."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.invitations.contracts import MeetingAgreement, MeetingDetails
from app.invitations.models import Invitation
from app.invitations.reminders import MeetingReminder, ReminderRequest, active, validate_time


def fixture() -> tuple[Invitation, datetime]:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    agreement = MeetingAgreement(
        version=3,
        status="confirmed",
        proposer="author",
        fields=["date", "time"],
        details=MeetingDetails(date="2026-12-05", time="18:30"),
        updated_at=now,
    )
    row = Invitation(
        id=uuid4(),
        status="published",
        expires_at=now + timedelta(days=10),
        meeting_agreement=agreement.model_dump(mode="json"),
    )
    return row, now


def test_reminder_uses_explicit_offset_and_lead() -> None:
    row, now = fixture()
    payload = ReminderRequest.model_validate(
        {"version": 3, "meeting_at": "2026-12-05T18:30:00+03:00", "lead_minutes": 60}
    )
    meeting, due = validate_time(row, payload, now)
    assert meeting == datetime(2026, 12, 5, 15, 30, tzinfo=UTC)
    assert due == datetime(2026, 12, 5, 14, 30, tzinfo=UTC)
    reminder = MeetingReminder(
        invitation_id=row.id,
        version=3,
        meeting_at=meeting,
        due_at=due,
        available_at=due,
        lead_minutes=60,
        status="ready",
        attempts=0,
    )
    assert active(row, reminder, due)
    assert not active(row, reminder, meeting)
    assert row.meeting_agreement is not None
    row.meeting_agreement = {**row.meeting_agreement, "status": "cancelled", "version": 4}
    assert not active(row, reminder, due)


def test_reminder_rejects_stale_incorrect_or_expired_time() -> None:
    row, now = fixture()
    for payload in (
        {"version": 2, "meeting_at": "2026-12-05T18:30:00+03:00", "lead_minutes": 60},
        {"version": 3, "meeting_at": "2026-12-05T18:31:00+03:00", "lead_minutes": 60},
        {"version": 3, "meeting_at": "2026-12-05T18:30:59+03:00", "lead_minutes": 60},
    ):
        with pytest.raises(HTTPException):
            validate_time(row, ReminderRequest.model_validate(payload), now)
    row.expires_at = now + timedelta(hours=1)
    with pytest.raises(HTTPException):
        validate_time(
            row,
            ReminderRequest.model_validate(
                {"version": 3, "meeting_at": "2026-12-05T18:30:00+03:00", "lead_minutes": 60}
            ),
            now,
        )
