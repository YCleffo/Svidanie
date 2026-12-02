from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException

from app.admin.metrica import DIMENSIONS, pkce_challenge, report_label, report_params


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
