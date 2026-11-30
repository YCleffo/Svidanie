from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.payments.models import PaymentOrder
from app.payments.provider import amount_text, matches, mock_payment, payload


def order() -> PaymentOrder:
    now = datetime.now(UTC)
    return PaymentOrder(
        id=uuid4(),
        invitation_id=uuid4(),
        creator_id=uuid4(),
        product="publication",
        invitation_revision=1,
        amount_minor=29901,
        label="Publication",
        mode="mock",
        shop_id="mock",
        return_url="https://example.invalid/account",
        status="creating",
        created_at=now,
        updated_at=now,
    )


def test_money_and_verification() -> None:
    row = order()
    assert amount_text(29901) == "299.01"
    data = mock_payment(row, "succeeded")
    assert matches(row, data)
    assert not matches(row, data.model_copy(update={"test": False}))
    data.amount.value = "0.01"
    assert not matches(row, data)
    data.amount.value = "NaN"
    assert not matches(row, data)


def test_provider_payload() -> None:
    row = order()
    row.mode = "yookassa_live"
    assert payload(row)["payment_method_data"] == {"type": "sbp"}
    row.mode = "yookassa_test"
    assert payload(row)["payment_method_data"] == {"type": "bank_card"}


def test_provider_http_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    import json

    import httpx

    from app.config import settings
    from app.payments.provider import call, mode

    monkeypatch.setattr(settings, "payment_mode", "yookassa_test")
    monkeypatch.setattr(settings, "yookassa_shop_id", "synthetic-shop")
    monkeypatch.setattr(settings, "yookassa_secret_key", "test_synthetic")
    monkeypatch.setattr(settings, "payment_return_origin", "https://example.invalid")
    row = order()
    row.mode = "yookassa_test"
    row.shop_id = "synthetic-shop"
    assert mode() == "yookassa_test"
    real_client = httpx.AsyncClient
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

    def client(
        *, auth: tuple[str, str], timeout: int, follow_redirects: bool, trust_env: bool
    ) -> httpx.AsyncClient:
        assert not follow_redirects and not trust_env
        return real_client(auth=auth, timeout=timeout, transport=httpx.MockTransport(handler))

    monkeypatch.setattr("app.payments.provider.httpx.AsyncClient", client)

    async def check() -> None:
        first = await call("POST", row)
        assert first.status == "pending"
        row.provider_id = first.id
        second = await call("GET", row, first.id)
        assert second.status == "succeeded" and second.paid and matches(row, second)

    asyncio.run(check())
    assert calls == ["POST", "GET"]


def test_live_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import settings
    from app.payments.provider import mode

    monkeypatch.setattr(settings, "payment_mode", "yookassa_live")
    monkeypatch.setattr(settings, "yookassa_shop_id", "synthetic-shop")
    monkeypatch.setattr(settings, "yookassa_secret_key", "live_synthetic")
    monkeypatch.setattr(settings, "payment_return_origin", "https://example.invalid")
    monkeypatch.setattr(settings, "payment_live_approved", False)
    monkeypatch.setattr(settings, "payment_fiscal_external_confirmed", False)
    assert mode() == "disabled"


@pytest.mark.anyio
async def test_payment_publication_safety(monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi import HTTPException
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.invitations.models import Invitation
    from app.payments.contracts import Amount
    from app.payments.router import apply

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

    monkeypatch.setattr("app.payments.router.record_refund", no_refund_db)
    async with AsyncSession() as db:
        row = order()
        invitation = draft(row)
        data = mock_payment(row, "succeeded")
        data.refunded_amount = Amount(value="1.00", currency="RUB")
        await apply(db, row, invitation, data)
        assert row.status == "review" and invitation.status == "draft"
        assert invitation.token is None

        row = order()
        invitation = draft(row)
        invitation.revision += 1
        await apply(db, row, invitation, mock_payment(row, "succeeded"))
        assert row.status == "review" and invitation.token is None

        row = order()
        invitation = draft(row)
        data = mock_payment(row, "succeeded")
        data.paid = False
        with pytest.raises(HTTPException) as err:
            await apply(db, row, invitation, data)
        assert err.value.status_code == 409 and invitation.status == "draft"

        row = order()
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
