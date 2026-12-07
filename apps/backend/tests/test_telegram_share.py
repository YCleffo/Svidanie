import pytest
from fastapi import HTTPException

from app.config import settings
from app.invitations.telegram_share import share_origin


def test_share_canonical_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "auth_origins", "https://lovrenta.example/")
    assert share_origin() == "https://lovrenta.example"


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:8077",
        "https://user@lovrenta.example",
        "https://lovrenta.example/path",
        "https://lovrenta.example,https://other.example",
    ],
)
def test_share_rejects_invalid_origin(monkeypatch: pytest.MonkeyPatch, origin: str) -> None:
    monkeypatch.setattr(settings, "auth_origins", origin)
    with pytest.raises(HTTPException) as error:
        share_origin()
    assert error.value.status_code == 503


def test_publication_notification_link(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import UTC, datetime, timedelta

    from app.invitations.models import Invitation
    from bot.outbox import publication_text

    now = datetime.now(UTC)
    invitation = Invitation(token="test-token", expires_at=now + timedelta(days=1))
    monkeypatch.setattr(settings, "auth_origins", "https://lovrenta.example")
    for kind in ("published", "published_mock"):
        assert publication_text(kind, invitation, now).endswith(
            "https://lovrenta.example/invite/test-token"
        )
    invitation.expires_at = now
    assert "/invite/" not in publication_text("published", invitation, now)
    invitation.expires_at = now + timedelta(days=1)
    monkeypatch.setattr(settings, "auth_origins", "http://localhost:8077")
    assert "/invite/" not in publication_text("published", invitation, now)
