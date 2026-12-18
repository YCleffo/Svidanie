from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.admin.installation import InstallationView, approval_blockers
from app.legal import CustomVariableInput, LegalContent, LegalPreview, refresh_issues


def view(**overrides: object) -> InstallationView:
    base: dict[str, object] = dict(
        required=False,
        preview=False,
        production=True,
        vault_available=True,
        telegram_configured=True,
        telegram_username="fixture_bot",
        telegram_revision=1,
        telegram_ready=True,
        payments_configured=True,
        payment_policy_ready=True,
        legal_ready=True,
        executor_ready=True,
        branding_ready=True,
        tariffs_ready=True,
        payments_approved=False,
        public_since=datetime.now(UTC),
        completed_at=None,
    )
    base.update(overrides)
    return InstallationView.model_validate(base)


def test_refresh_all_route_registered_before_slug_route() -> None:
    from app.legal import router

    paths = [getattr(route, "path", "") for route in router.routes]
    assert paths.index("/api/admin/legal/refresh-all") < paths.index("/api/admin/legal/{slug}")


def test_custom_variable_input_validation() -> None:
    valid = CustomVariableInput(token="promo_discount", value="10 процентов скидки")
    assert valid.value == "10 процентов скидки"
    for token, value in (
        ("Promo", "value"),
        ("1promo", "value"),
        ("promo discount", "value"),
        ("p", "value"),
        ("promo_discount", ""),
        ("promo_discount", "<b>bold</b>"),
    ):
        with pytest.raises(ValidationError):
            CustomVariableInput(token=token, value=value)


def test_approval_blockers_ignore_legal_documents() -> None:
    assert approval_blockers(view(legal_ready=False)) == []
    assert approval_blockers(view(telegram_ready=False)) == ["telegram_ready"]
    assert approval_blockers(
        view(executor_ready=False, tariffs_ready=False, payment_policy_ready=False)
    ) == ["payment_policy_ready", "executor_ready", "tariffs_ready"]


def test_refresh_issues_summarizes_validation() -> None:
    preview = LegalPreview(
        document=LegalContent(title="t", body="b", notice="", effective_on=date(2026, 12, 18)),
        unknown=["gone"],
        invalid_links=[],
        split_tokens=[],
        missing=["inn"],
        fingerprint="0" * 64,
    )
    detail = refresh_issues(preview, ["inn"])
    assert detail is not None
    assert "gone" in detail and "inn" in detail
    clean = preview.model_copy(update={"unknown": [], "missing": []})
    assert refresh_issues(clean, []) is None
