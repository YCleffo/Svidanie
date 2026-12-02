from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.invitations.contracts import (
    GiftReply,
    InvitationContent,
    MeetingLocation,
    RecipientReply,
    ScenarioCustomization,
)
from bot.notifications import reply_message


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


def test_meeting_options_allow_full_presets_and_explicit_empty_list() -> None:
    choices = [str(i) for i in range(30)]
    scenario = ScenarioCustomization.model_validate(
        {"meeting": {}, "options": {"food": choices, "activity": []}}
    )
    assert scenario.options["food"] == choices
    assert scenario.options["activity"] == []
    with pytest.raises(ValidationError):
        ScenarioCustomization.model_validate(
            {"meeting": {}, "options": {"food": choices + ["extra"]}}
        )
    with pytest.raises(ValidationError):
        ScenarioCustomization.model_validate(
            {"meeting": {}, "options": {"food": [" "]}}
        )


def test_mixed_meeting_plan_protects_author_values() -> None:
    content = InvitationContent.model_validate(
        {
            "recipient": "",
            "message": "",
            "theme": "rose",
            "mode": "invitation",
            "scenario": {
                "meeting": {
                    "owners": {"time": "author", "place": "author", "food": "author"},
                    "values": {"time": "18:30", "place": "Park", "food": "Pizza"},
                    "location": {"latitude": 56.8, "longitude": 60.6},
                },
                "options": {"activity": ["Cinema"]},
            },
        }
    )
    reply = RecipientReply.model_validate(
        {
            "decision": "accepted",
            "answers": {
                "time": "18:30",
                "place": "Park",
                "food": "Pizza",
                "activity": "My own choice",
                "drinks": "Tea",
            },
            "location": {"latitude": 56.8, "longitude": 60.6},
        }
    )
    assert content.accepts(reply)
    assert not content.accepts(
        reply.model_copy(update={"answers": {**reply.answers, "time": "19:00"}})
    )
    assert not content.accepts(reply.model_copy(update={"location": None}))
    assert content.accepts(RecipientReply(decision="declined"))
    optional = InvitationContent.model_validate(
        {
            "recipient": "",
            "message": "",
            "theme": "rose",
            "mode": "invitation",
            "scenario": {"meeting": {}},
        }
    )
    assert optional.accepts(RecipientReply(decision="accepted"))


@pytest.mark.parametrize(
    "plan",
    [
        {"owners": {"time": "author"}, "values": {"time": "25:00"}},
        {"owners": {"date": "author"}, "values": {"date": "2026-02-30"}},
        {"owners": {"food": "author"}, "values": {}},
        {"owners": {}, "values": {"food": "Pizza"}},
        {"owners": {}, "location": {"latitude": 56.8, "longitude": 60.6}},
    ],
)
def test_invalid_meeting_plan(plan: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ScenarioCustomization.model_validate({"meeting": plan})


def test_omitted_meeting_fields_are_rejected() -> None:
    content = InvitationContent.model_validate(
        {
            "recipient": "",
            "message": "",
            "theme": "rose",
            "mode": "invitation",
            "scenario": {"meeting": {"owners": {"place": "omitted", "food": "omitted"}}},
        }
    )
    assert content.accepts(RecipientReply(decision="accepted", answers={"activity": "Бильярд"}))
    assert not content.accepts(RecipientReply(decision="accepted", answers={"food": "Пицца"}))
    assert not content.accepts(RecipientReply(decision="accepted", answers={"place": "Парк"}))
    assert not content.accepts(
        RecipientReply(decision="accepted", location=MeetingLocation(latitude=55, longitude=37))
    )


def test_gift_reply_requires_a_gift_and_appears_in_telegram_message() -> None:
    legacy = InvitationContent.model_validate(
        {"recipient": "", "message": "", "theme": "rose", "mode": "greeting"}
    )
    gift = InvitationContent.model_validate(
        {**legacy.model_dump(), "scenario": {"gift": {"kind": "birthday"}}}
    )
    response = RecipientReply(
        decision="finished", gift=GiftReply(choice="Книга", note="Спасибо за подарок!")
    )
    assert gift.accepts(response)
    assert not legacy.accepts(response)
    assert gift.accepts(RecipientReply(decision="finished"))
    assert "Идея для подарка: Книга" in reply_message(response)
    assert "Пожелание: Спасибо за подарок!" in reply_message(response)
    assert "Занятие: Бильярд" in reply_message(
        RecipientReply(decision="accepted", answers={"activity": "Бильярд"})
    )
