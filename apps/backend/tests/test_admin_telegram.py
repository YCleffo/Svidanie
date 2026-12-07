import pytest

from app.auth.models import Account, AdminTelegramChallenge
from app.auth.security import new_token, token_digest
from app.auth.telegram_link import LinkStatus, status_view
from app.config import settings


def test_link_status_does_not_expose_challenge_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "telegram_auth_enabled", True)
    monkeypatch.setattr(settings, "telegram_bot_token", "synthetic")
    monkeypatch.setattr(settings, "telegram_bot_username", "synthetic_bot")
    account = Account(login="test", password_hash="not-a-real-password", telegram_id=123)
    challenge = AdminTelegramChallenge(code_hash=token_digest(new_token()), candidate_id=456)
    status = status_view(account, challenge)
    assert status.available
    assert status.telegram_id == 123
    assert status.candidate_id == 456
    assert status.status == "confirmed"
    assert "code_hash" not in status.model_dump()
    assert "session_hash" not in status.model_dump()


def test_empty_status() -> None:
    assert LinkStatus(available=False).status == "idle"
