"""Meeting state machine: both sides, stale updates and immutable confirmation."""

from datetime import UTC, datetime

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.invitations.contracts import (
    MeetingAction,
    MeetingAgreement,
    MeetingDetails,
    MeetingPlan,
    RecipientReply,
)
from app.invitations.meeting import change


def initial() -> MeetingAgreement:
    return MeetingAgreement.initial(
        MeetingPlan(negotiate=True),
        RecipientReply(
            decision="accepted", answers={"date": "2027-01-10", "time": "18:30", "place": "Cafe"}
        ),
        datetime.now(UTC),
    )


def test_confirm_requires_other_party_and_current_version() -> None:
    first = initial()
    with pytest.raises(HTTPException) as same:
        change(first, MeetingAction(version=1, action="confirm"), "recipient", datetime.now(UTC))
    assert same.value.status_code == 409
    proposed = change(
        first,
        MeetingAction(
            version=1,
            action="propose",
            details=MeetingDetails(date="2027-01-11", time="19:30", place="Park"),
        ),
        "author",
        datetime.now(UTC),
    )
    assert proposed.version == 2 and proposed.proposer == "author" and proposed.status == "pending"
    with pytest.raises(HTTPException) as stale:
        change(proposed, MeetingAction(version=1, action="confirm"), "recipient", datetime.now(UTC))
    assert stale.value.status_code == 409
    final = change(
        proposed, MeetingAction(version=2, action="confirm"), "recipient", datetime.now(UTC)
    )
    assert final.status == "confirmed" and final.details == proposed.details
    with pytest.raises(HTTPException):
        change(
            final,
            MeetingAction(version=3, action="propose", details=first.details),
            "author",
            datetime.now(UTC),
        )
    cancelled = change(
        final, MeetingAction(version=3, action="cancel"), "author", datetime.now(UTC)
    )
    assert cancelled.status == "cancelled"
    with pytest.raises(HTTPException):
        change(
            cancelled, MeetingAction(version=4, action="confirm"), "recipient", datetime.now(UTC)
        )


def test_incomplete_or_omitted_fields_cannot_be_confirmed() -> None:
    first = MeetingAgreement.initial(
        MeetingPlan(negotiate=True, owners={"place": "omitted"}),
        RecipientReply(decision="accepted", answers={"date": "2027-01-10"}),
        datetime.now(UTC),
    )
    assert first.fields == ["date", "time"]
    with pytest.raises(HTTPException):
        change(first, MeetingAction(version=1, action="confirm"), "author", datetime.now(UTC))
    with pytest.raises(HTTPException) as invalid:
        change(
            first,
            MeetingAction(
                version=1,
                action="propose",
                details=MeetingDetails(date="2027-01-10", time="12:00", place="unexpected"),
            ),
            "author",
            datetime.now(UTC),
        )
    assert invalid.value.status_code == 422


def test_temporal_options_validation() -> None:
    assert MeetingPlan(date_options=["2027-01-10"], time_options=["18:30"]).date_options == [
        "2027-01-10"
    ]
    for raw in (
        {"date_options": ["2027-02-31"]},
        {"time_options": ["25:30"]},
        {"date_options": ["2027-01-10", "2027-01-10"]},
        {"owners": {"time": "author"}, "values": {"time": "12:00"}, "time_options": ["13:00"]},
        {"negotiate": True, "owners": {"date": "omitted", "time": "omitted", "place": "omitted"}},
    ):
        with pytest.raises(ValidationError):
            MeetingPlan.model_validate(raw)
