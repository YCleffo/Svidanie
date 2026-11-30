from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.invitations.contracts import InvitationContent, RecipientReply, ScenarioCustomization


def test_legacy_defaults_and_custom_choices() -> None:
    body = {"recipient": "", "message": "", "theme": "rose", "mode": "invitation"}
    legacy = InvitationContent.model_validate(body)
    assert legacy.scenario == ScenarioCustomization()
    assert legacy.accepts(
        RecipientReply(
            decision="accepted",
            answers={"date": "2030-12-01", "time": "18:30", "place": "Park", "food": "Anything"},
        )
    )
    custom = InvitationContent.model_validate(
        {
            **body,
            "scenario": {
                "titles": {"decision": "Choose"},
                "buttons": {"decline": "No thanks"},
                "options": {"food": ["Pizza", "Sushi"]},
            },
        }
    )
    assert custom.accepts(
        RecipientReply(
            decision="accepted",
            answers={"date": "2030-12-01", "time": "18:30", "place": "Park", "food": "Pizza"},
        )
    )
    assert not custom.accepts(
        RecipientReply(
            decision="accepted",
            answers={"date": "2030-12-01", "time": "18:30", "place": "Park", "food": "Other"},
        )
    )
    assert not custom.accepts(RecipientReply(decision="accepted"))
    assert custom.accepts(RecipientReply(decision="declined"))
    assert custom.accepts(
        RecipientReply(
            decision="accepted", answers={"date": "2027-01-01", "time": "18:30", "place": "Park"}
        )
    )


@pytest.mark.parametrize(
    "data",
    [
        {"titles": {"unknown": "X"}},
        {"titles": {"opening": "X" * 121}},
        {"buttons": {"accept": "X" * 61}},
        {"buttons": {"unknown": "X"}},
        {"options": {"date": ["Tomorrow"]}},
        {"options": {"food": ["Pizza", " pizza "]}},
        {"options": {"place": [""]}},
        {"options": {"activity": []}},
        {"options": {"food": [str(i) for i in range(7)]}},
        {"photos": {"opening": "https://example.invalid/photo.png"}},
        {"photos": {"unknown": str(uuid4())}},
        {"unrecognized": True},
    ],
)
def test_invalid_customization(data: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ScenarioCustomization.model_validate(data)
