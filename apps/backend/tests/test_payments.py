import json
from datetime import timedelta

import httpx
import pytest

from app.config import settings
from app.payments.contracts import TariffView
from app.payments.models import PaymentOrder
from app.payments.provider import amount_text, matches, mock_payment, mode, payload
from tests.helpers import make_payment_order, patch_yookassa_client


def test_tariff_old_price_must_exceed_current() -> None:
    valid = TariffView.model_validate(
        {
            "label": "Publication",
            "amount_minor": 9900,
            "old_amount_minor": 19900,
            "enabled": True,
            "revision": 1,
        }
    )
    assert valid.old_amount_minor == 19900
    for old in (9900, 9800, 99):
        with pytest.raises(ValueError):
            TariffView.model_validate(
                {
                    "label": "Publication",
                    "amount_minor": 9900,
                    "old_amount_minor": old,
                    "enabled": True,
                    "revision": 1,
                }
            )


def test_money_and_verification() -> None:
    row = make_payment_order(amount_minor=29901)
    assert amount_text(29901) == "299.01"
    data = mock_payment(row, "succeeded")
    assert matches(row, data)
    assert not matches(row, data.model_copy(update={"test": False}))
    data.amount.value = "0.01"
    assert not matches(row, data)
    data.amount.value = "NaN"
    assert not matches(row, data)


def test_provider_payload() -> None:
    row = make_payment_order(amount_minor=29901)
    row.mode = "yookassa_live"
    assert payload(row)["payment_method_data"] == {"type": "sbp"}
    row.mode = "yookassa_test"
    assert payload(row)["payment_method_data"] == {"type": "bank_card"}


@pytest.mark.anyio
async def test_provider_http_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.payments.provider import call

    monkeypatch.setattr(settings, "payment_mode", "yookassa_test")
    monkeypatch.setattr(settings, "payment_test_guard", "isolated-ci-only")
    monkeypatch.setattr(settings, "telegram_bot_token", "synthetic-test-token")
    monkeypatch.setattr(settings, "yookassa_shop_id", "synthetic-shop")
    monkeypatch.setattr(settings, "yookassa_secret_key", "test_synthetic")
    monkeypatch.setattr(settings, "payment_return_origin", "https://example.invalid")
    row = make_payment_order(mode="yookassa_test", shop_id="synthetic-shop", amount_minor=29901)
    assert mode() == "yookassa_test"
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        assert request.url.host == "api.yookassa.ru"
        assert request.headers["Authorization"].startswith("Basic ")
        if request.method == "POST":
            assert request.headers["Idempotence-Key"] == str(row.id)
            assert json.loads(request.content) == payload(row)
        else:
            assert request.url.path.endswith(str(row.id))
        data = mock_payment(row, "pending" if request.method == "POST" else "succeeded")
        data.recipient.account_id = row.shop_id
        return httpx.Response(200, json=data.model_dump(mode="json"))

    patch_yookassa_client(monkeypatch, "app.payments.provider.httpx.AsyncClient", handler)
    first = await call("POST", row)
    assert first.status == "pending"
    row.provider_id = first.id
    second = await call("GET", row, first.id)
    assert second.status == "succeeded" and second.paid and matches(row, second)
    assert calls == ["POST", "GET"]


def test_live_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "payment_mode", "yookassa_live")
    monkeypatch.setattr(settings, "yookassa_shop_id", "synthetic-shop")
    monkeypatch.setattr(settings, "yookassa_secret_key", "live_synthetic")
    monkeypatch.setattr(settings, "payment_return_origin", "https://example.invalid")
    monkeypatch.setattr(settings, "payment_live_approved", False)
    monkeypatch.setattr(settings, "payment_fiscal_external_confirmed", False)
    assert mode() == "disabled"


def test_ci_mock_is_local_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "payment_mode", "mock")
    monkeypatch.setattr(settings, "payment_test_guard", "isolated-ci-only")
    monkeypatch.setattr(settings, "telegram_bot_token", "synthetic-test-token")
    monkeypatch.setattr(settings, "deployment_mode", "local")
    assert mode() == "mock"

    monkeypatch.setattr(settings, "deployment_mode", "production")
    assert mode() == "disabled"


@pytest.mark.anyio
async def test_payment_publication_safety(monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi import HTTPException
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.invitations.models import Invitation
    from app.payments.contracts import Amount
    from app.payments.service import apply

    def draft(row: PaymentOrder) -> Invitation:
        return Invitation(
            id=row.invitation_id,
            creator_id=row.creator_id,
            status="draft",
            revision=row.invitation_revision,
            token=None,
        )

    async def no_refund_db(*args: object) -> int:
        return 0

    monkeypatch.setattr("app.payments.service.record_refund", no_refund_db)
    async with AsyncSession() as db:
        row = make_payment_order(amount_minor=29901)
        invitation = draft(row)
        data = mock_payment(row, "succeeded")
        data.refunded_amount = Amount(value="1.00", currency="RUB")
        await apply(db, row, invitation, data)
        assert row.status == "review" and invitation.status == "draft"
        assert invitation.token is None

        row = make_payment_order(amount_minor=29901)
        invitation = draft(row)
        invitation.revision += 1
        await apply(db, row, invitation, mock_payment(row, "succeeded"))
        assert row.status == "review" and invitation.token is None

        row = make_payment_order(amount_minor=29901)
        invitation = draft(row)
        data = mock_payment(row, "succeeded")
        data.paid = False
        with pytest.raises(HTTPException) as err:
            await apply(db, row, invitation, data)
        assert err.value.status_code == 409 and invitation.status == "draft"

        row = make_payment_order(amount_minor=29901)
        invitation = draft(row)
        data = mock_payment(row, "succeeded")
        await apply(db, row, invitation, data)
        token = invitation.token
        expiry = invitation.expires_at
        assert expiry == row.updated_at + timedelta(days=30)
        await apply(db, row, invitation, data)
        assert row.status == "succeeded" and invitation.status == "published"
        assert token and invitation.token == token and invitation.revision == 2
        assert invitation.expires_at == expiry


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("bot_enabled", "guard", "expected"),
    [(True, "", True), (False, "", False), (True, "isolated-ci-only", False)],
)
async def test_mock_publication_notification(
    monkeypatch: pytest.MonkeyPatch, bot_enabled: bool, guard: str, expected: bool
) -> None:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.invitations.models import Invitation
    from app.payments.service import apply

    monkeypatch.setattr(settings, "deployment_mode", "local")
    monkeypatch.setattr(settings, "bot_enabled", bot_enabled)
    monkeypatch.setattr(settings, "payment_test_guard", guard)
    calls: list[str] = []

    async def record(*args: object, **kwargs: object) -> None:
        calls.append(str(args[3]))

    monkeypatch.setattr("app.payments.service.enqueue", record)
    row = make_payment_order()
    invitation = Invitation(
        id=row.invitation_id,
        creator_id=row.creator_id,
        status="draft",
        revision=row.invitation_revision,
    )
    async with AsyncSession() as db:
        data = mock_payment(row, "succeeded")
        await apply(db, row, invitation, data)
        await apply(db, row, invitation, data)
    assert calls == (["published_mock"] if expected else [])
