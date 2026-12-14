from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from pydantic import SecretStr

from app.admin import metrica
from app.admin.metrica import DIMENSIONS, pkce_challenge, report_label, report_params
from app.config import settings


def test_pkce_matches_rfc7636() -> None:
    verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert pkce_challenge(verifier) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_whitelisted_reports_and_dates() -> None:
    end = datetime.now(UTC).date()
    start = end - timedelta(days=6)
    for kind in ["overview", "timeseries", "pages", "goals", *DIMENSIONS]:
        columns, params = report_params(kind, start, end, "123", 20, 1)
        assert columns and params["ids"] == "123"
        assert "metrics" in params
    with pytest.raises(HTTPException):
        report_params("arbitrary", start, end, "123", 20, 1)
    with pytest.raises(HTTPException):
        report_params("overview", end, start, "123", 20, 1)


def test_private_invitation_paths_are_masked() -> None:
    assert report_label("pages", "/invite/private-token?utm_source=x") == "/invite/…"
    assert report_label("entrances", "https://example.test/constructor?secret=x") == "/constructor"


def test_database_oauth_credentials_and_binding(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "metrica_encryption_key", SecretStr(""))
    monkeypatch.setattr(
        settings, "payment_credentials_key", SecretStr(Fernet.generate_key().decode())
    )
    monkeypatch.setattr(settings, "metrica_client_id", "legacy")
    monkeypatch.setattr(settings, "metrica_client_secret", SecretStr("legacy-fixture"))
    row = metrica.MetricaIntegration(id=1)
    assert metrica.require_config(row) == ("legacy", "legacy-fixture")
    row.oauth_client_id = "new-client"
    row.oauth_client_secret = metrica.encrypt("new-client:new-secret")
    assert metrica.require_config(row) == ("new-client", "new-secret")
    ciphertext = row.oauth_client_secret
    assert ciphertext is not None and "new-secret" not in ciphertext
    status = metrica.status_of(row, "fixture")
    assert status.configured and status.client_id == "new-client"
    assert "new-secret" not in status.model_dump_json()
    row.oauth_client_id = "wrong-client"
    assert not metrica.status_of(row, "fixture").configured
    row.oauth_client_secret = "invalid-ciphertext"
    assert not metrica.status_of(row, "fixture").configured
    row.oauth_client_secret = None
    assert metrica.require_config(row) == ("wrong-client", "")
    assert metrica.status_of(row, "fixture").configured
