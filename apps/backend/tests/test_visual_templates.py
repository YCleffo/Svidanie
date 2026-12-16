import pytest
from pydantic import ValidationError

from app.catalog.contracts import TemplateContent


def test_visual_options_are_typed_and_independent_of_scenario() -> None:
    body = {
        "label": "Evening",
        "title": "Meet?",
        "message": "A personal message",
        "themes": ["rose", "sage", "cream", "midnight", "lavender", "peach"],
        "default_theme": "midnight",
        "mode": "invitation",
        "animation": "unfold",
    }
    assert TemplateContent.model_validate(body).mode == "invitation"
    for animation in ("none", "fade", "unfold", "celebrate", "bloom"):
        assert (
            TemplateContent.model_validate({**body, "animation": animation}).animation == animation
        )
    for invalid in (
        {"animation": "custom-js"},
        {"default_theme": "unknown"},
        {"default_theme": "rose-vivid"},
        {"themes": ["rose", "rose"]},
        {"themes": ["rose-vivid"], "default_theme": "rose-vivid"},
        {"fields": ["place"]},
    ):
        with pytest.raises(ValidationError):
            TemplateContent.model_validate({**body, **invalid})
