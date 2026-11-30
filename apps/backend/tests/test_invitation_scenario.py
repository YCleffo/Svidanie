import pytest
from pydantic import ValidationError

from app.catalog.contracts import TemplateContent
from app.invitations.contracts import (
    InvitationContent,
    InvitationPersonalization,
    MeetingLocation,
    RecipientReply,
)


def test_recipient_owns_planning() -> None:
    template = TemplateContent(
        label="Meeting",
        title="Meet?",
        message="Hello",
        themes=["rose"],
        default_theme="rose",
        mode="invitation",
    )
    body = InvitationPersonalization(recipient="Test", message="Hello", theme="rose")
    row = InvitationContent.from_template(body, template)
    assert row.accepts(
        RecipientReply(
            decision="accepted",
            answers={
                "date": "2030-12-01",
                "time": "18:30",
                "place": "Anywhere",
                "food": "Any food",
                "activity": "Walk",
            },
        )
    )
    assert not row.accepts(RecipientReply(decision="accepted"))
    assert not row.accepts(RecipientReply(decision="accepted", answers={"date": "2030-12-01"}))
    assert not row.accepts(RecipientReply(decision="accepted", answers={"time": "18:30"}))
    assert not row.accepts(
        RecipientReply(decision="accepted", answers={"date": "2030-12-01", "time": "18:30"})
    )
    with pytest.raises(ValidationError):
        RecipientReply(
            decision="accepted", answers={"date": "2030-12-01", "time": "18:30", "place": " "}
        )
    assert row.accepts(
        RecipientReply(
            decision="accepted",
            answers={"date": "2030-12-01", "time": "18:30", "place": "Our place"},
        )
    )
    assert row.accepts(RecipientReply(decision="declined"))
    assert not row.accepts(RecipientReply(decision="finished"))
    greeting = InvitationContent.from_template(
        body, template.model_copy(update={"mode": "greeting"})
    )
    assert greeting.accepts(RecipientReply(decision="finished"))
    assert not greeting.accepts(RecipientReply(decision="accepted"))


def test_creator_cannot_control_recipient_choices() -> None:
    body = {"recipient": "", "message": "", "theme": "rose"}
    for extra in (
        {"fields": ["place"]},
        {"mode": "greeting"},
        {"choice_options": {"place": ["Park"]}},
        {"date": "2026-12-01"},
        {"time": "18:30"},
        {"place": "Park"},
    ):
        with pytest.raises(ValidationError):
            InvitationPersonalization.model_validate({**body, **extra})


def test_location_compatible_and_free_text() -> None:
    row = InvitationContent.model_validate(
        {
            "recipient": "",
            "message": "",
            "theme": "rose",
            "mode": "invitation",
            "scenario": {"options": {"place": ["Park"], "food": ["Pizza"]}},
        }
    )
    legacy = RecipientReply.model_validate(
        {"decision": "accepted", "answers": {"place": "Our place"}}
    )
    assert legacy.location is None
    assert legacy.model_dump(mode="json", exclude_none=True) == {
        "decision": "accepted",
        "answers": {"place": "Our place"},
    }
    position = MeetingLocation(latitude=55.5, longitude=37.5, address="Address", source="geoapify")
    reply = RecipientReply(
        decision="accepted",
        answers={"date": "2030-12-01", "time": "18:30", "place": "Our place"},
        location=position,
    )
    assert row.accepts(reply)
    assert RecipientReply.model_validate(reply.model_dump(mode="json")) == reply
    assert not row.accepts(legacy)
    assert row.accepts(
        RecipientReply(
            decision="accepted", answers={"date": "2030-12-01", "time": "18:30"}, location=position
        )
    )
    assert not row.accepts(
        RecipientReply(
            decision="accepted", answers={"date": "2030-12-01", "time": "18:30", "food": "Other"}
        )
    )


@pytest.mark.parametrize("latitude, longitude", [(91.0, 0.0), (0.0, -181.0), (float("nan"), 0.0)])
def test_invalid_coordinates(latitude: float, longitude: float) -> None:
    with pytest.raises(ValidationError):
        MeetingLocation(latitude=latitude, longitude=longitude)


def test_declined_reply_cannot_store_coordinates() -> None:
    with pytest.raises(ValidationError):
        RecipientReply.model_validate(
            {"decision": "declined", "location": {"latitude": 0, "longitude": 0}}
        )
