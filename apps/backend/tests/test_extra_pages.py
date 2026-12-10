from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.invitations.contracts import ScenarioCustomization


def test_extra_pages_preserve_order_and_default_to_empty() -> None:
    assert ScenarioCustomization().pages == []
    scenario = ScenarioCustomization.model_validate(
        {
            "pages": [
                {"title": "  First  ", "message": "A"},
                {"title": "", "message": "Second"},
            ]
        }
    )
    assert [(page.title, page.message) for page in scenario.pages] == [
        ("First", "A"),
        ("", "Second"),
    ]
    assert ScenarioCustomization.model_validate(scenario.model_dump(mode="json")) == scenario


def test_extra_page_can_contain_just_an_attached_photo_reference() -> None:
    identifier = uuid4()
    scenario = ScenarioCustomization.model_validate({"pages": [{"photo_id": str(identifier)}]})
    assert scenario.pages[0].photo_id == identifier
    assert scenario.model_dump(mode="json")["pages"][0]["photo_id"] == str(identifier)


@pytest.mark.parametrize(
    "pages",
    [
        [{"title": " ", "message": " "}],
        [{"title": "x" * 81}],
        [{"message": "x" * 501}],
        [{"title": "page"}] * 6,
        [{"title": "page", "unknown": True}],
        [{"title": "page", "photo_id": "pending-local-file"}],
    ],
)
def test_extra_pages_reject_invalid_content(pages: list[dict[str, object]]) -> None:
    with pytest.raises(ValidationError):
        ScenarioCustomization.model_validate({"pages": pages})
