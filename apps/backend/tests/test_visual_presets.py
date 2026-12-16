"""Reusable visual presets use the published catalog's design policy."""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.catalog.contracts import TemplateContent
from app.invitations.presets import PresetSettings, validate_design


def test_preset_has_only_visual_settings() -> None:
    raw = {
        "name": "  My design  ",
        "template_id": "meeting",
        "theme": "rose",
        "background": {"effect": "none"},
        "opening_effect": "hearts",
    }
    payload = PresetSettings.model_validate(raw)
    assert payload.name == "My design"
    for extra in ("pin", "recipient", "message", "token", "media_ids", "opens_at"):
        with pytest.raises(ValidationError):
            PresetSettings.model_validate({**raw, extra: "unexpected"})
    with pytest.raises(ValidationError):
        PresetSettings.model_validate({**raw, "name": " "})


def test_preset_respects_published_policy() -> None:
    template = TemplateContent.model_validate(
        {
            "label": "Meeting",
            "title": "Meeting",
            "message": "Hello",
            "themes": ["rose"],
            "default_theme": "rose",
            "mode": "invitation",
            "background": {"effects": ["none", "hearts"], "max_density": 2, "max_speed": 2},
        }
    )
    raw = {
        "name": "Design",
        "template_id": "meeting",
        "theme": "rose",
        "background": {"effect": "hearts", "density": 1},
        "opening_effect": "hearts",
    }
    validate_design(PresetSettings.model_validate(raw), template)
    validate_design(PresetSettings.model_validate({**raw, "theme": "rose-vivid"}), template)
    for invalid in (
        {**raw, "theme": "navy"},
        {**raw, "theme": "sage-vivid"},
        {**raw, "background": {"effect": "snow"}},
        {**raw, "background": {"effect": "hearts", "density": 3}},
    ):
        with pytest.raises(HTTPException) as exc:
            validate_design(PresetSettings.model_validate(invalid), template)
        assert exc.value.status_code == 422
