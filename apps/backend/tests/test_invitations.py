from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.invitations.contracts import InvitationContent, RecipientReply
from app.invitations.router import creation_id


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


def test_creation_key_is_stable_and_owner_scoped() -> None:
    owner, other, key = uuid4(), uuid4(), uuid4()
    assert creation_id(owner, key) == creation_id(owner, key)
    assert creation_id(owner, key) != creation_id(other, key)
    assert creation_id(owner, key) != creation_id(owner, uuid4())
