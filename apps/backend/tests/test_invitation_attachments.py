from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.invitations.attachments import referenced
from app.invitations.contracts import AttachmentSettings
from app.media.models import MediaAsset


def test_attachment_contract() -> None:
    first, second = uuid4(), uuid4()
    assert AttachmentSettings(media_ids=[first, second]).media_ids == [first, second]
    assert AttachmentSettings(media_ids=[]).media_ids == []
    assert AttachmentSettings().media_ids == []
    for payload in (
        {"media_ids": [first, first]},
        {"media_id": first},
        {"media_ids": None},
        {"media_ids": [uuid4() for _ in range(6)]},
    ):
        with pytest.raises(ValidationError):
            AttachmentSettings.model_validate(payload)


def test_attachment_reference_query() -> None:
    sql = str(select(MediaAsset.id).where(~referenced()).compile(dialect=postgresql.dialect()))
    assert "invitation_attachments" in sql
    assert "invitations.media_id = media_assets.id" not in sql
    assert "invitation_attachments.media_id = media_assets.id" in sql
    assert "FROM invitations, media_assets" not in sql
    assert "FROM invitation_attachments, media_assets" not in sql


def test_media_placement_contract() -> None:
    from app.invitations.contracts import ScenarioCustomization

    first, second = uuid4(), uuid4()
    scenario = ScenarioCustomization(media_layout={first: "background", second: "step"})
    assert scenario.model_dump(mode="json")["media_layout"] == {
        str(first): "background",
        str(second): "step",
    }
    assert ScenarioCustomization().media_layout == {}
    for payload in (
        {"media_layout": {"local": "above"}},
        {"media_layout": {first: "unknown"}},
        {"media_layout": {uuid4(): "below" for _ in range(6)}},
    ):
        with pytest.raises(ValidationError):
            ScenarioCustomization.model_validate(payload)
