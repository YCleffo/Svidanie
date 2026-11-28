import pytest
from pydantic import ValidationError

from app.catalog.contracts import TemplateContent
from app.invitations.contracts import InvitationContent, InvitationPersonalization, RecipientReply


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
            answers={"place": "Anywhere", "food": "Any food", "activity": "Walk"},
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
