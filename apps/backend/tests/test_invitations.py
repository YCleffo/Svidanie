import pytest
from pydantic import ValidationError

from app.invitations.contracts import InvitationContent, RecipientReply


def test_reply_validation() -> None:
    assert (
        RecipientReply(
            decision="accepted", answers={"date": "2026-12-01", "time": "18:30"}
        ).decision
        == "accepted"
    )
    for data in (
        {"decision": "declined", "answers": {"place": "Park"}},
        {"decision": "accepted", "answers": {"date": "invalid"}},
        {"decision": "accepted", "answers": {"time": "25:00"}},
    ):
        with pytest.raises(ValidationError):
            RecipientReply.model_validate(data)


def test_content_validation() -> None:
    for fields in (["date"], ["date", "date"]):
        with pytest.raises(ValidationError):
            InvitationContent.model_validate(
                {
                    "recipient": "",
                    "message": "",
                    "theme": "rose",
                    "mode": "greeting",
                    "fields": fields,
                }
            )
