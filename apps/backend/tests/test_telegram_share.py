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
