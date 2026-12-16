import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.catalog.contracts import Background, BackgroundPolicy, TemplateContent
from app.invitations.contracts import InvitationContent, InvitationPersonalization, Snapshot
from app.invitations.router import validate_content


def test_background_policy_and_snapshot() -> None:
    policy = BackgroundPolicy(
        effects=["none", "snow"], default=Background(effect="snow"), max_density=2
    )
    template = TemplateContent(
        label="Meeting",
        title="Meet?",
        message="Hello",
        themes=["rose"],
        default_theme="rose",
        mode="invitation",
        background=policy,
    )
    snapshot = Snapshot(
        category_id="meeting", category_label="Date", icon="heart", template=template
    )
    body = InvitationPersonalization(recipient="A", message="Hello", theme="rose")
    assert InvitationContent.from_template(body, template).background.effect == "snow"
    changed = InvitationPersonalization(
        recipient="A", message="Hello", theme="rose", background=Background(effect="none")
    )
    assert InvitationContent.from_template(changed, template).background.effect == "none"
    vivid = InvitationPersonalization(recipient="A", message="Hello", theme="rose-vivid")
    assert InvitationContent.from_template(vivid, template).theme == "rose-vivid"
    validate_content(vivid, snapshot)
    with pytest.raises(HTTPException) as exc:
        validate_content(
            InvitationPersonalization(recipient="A", message="Hello", theme="sage-vivid"), snapshot
        )
    assert exc.value.status_code == 422
    for background in (Background(effect="hearts"), Background(effect="snow", density=3)):
        with pytest.raises(HTTPException) as exc:
            validate_content(
                InvitationPersonalization(
                    recipient="A", message="Hello", theme="rose", background=background
                ),
                snapshot,
            )
        assert exc.value.status_code == 422


def test_background_bounds() -> None:
    for value in (
        {"density": 4},
        {"speed": 0},
        {"opacity": 100},
        {"effect": "script"},
        {"palette": "url()"},
    ):
        with pytest.raises(ValidationError):
            Background.model_validate(value)
    for palette in ("pastel-vivid", "warm-vivid", "cool-vivid", "gold-vivid", "rainbow-vivid"):
        assert Background.model_validate({"palette": palette}).palette == palette
    with pytest.raises(ValidationError):
        BackgroundPolicy(effects=["snow"])
    with pytest.raises(ValidationError):
        BackgroundPolicy(effects=["none", "none"])
