"""Provider lifecycle regression with synthetic DB fixtures and mocked provider calls."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from sqlalchemy import func, select

from app.auth.models import Account, Session
from app.auth.router import COOKIE, sessions
from app.auth.security import new_token, token_digest
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate
from app.invitations.models import Invitation
from app.invitations.router import create
from app.main import app
from app.payments.contracts import Amount, ProviderPayment
from app.payments.models import FinanceEvent, PaymentOrder, RefundOperation
from app.payments.provider import ProviderUnavailable, mock_payment
from app.payments.refund_provider import ProviderRefund
from app.payments.refund_service import router as regression_router
from app.payments.service import apply

app.include_router(regression_router)

SHOP = "contract-fixture-shop"


async def fixture():
    owner, admin, order_id, payment_id = uuid4(), uuid4(), uuid4(), uuid4()
    token = new_token()
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        db.add(
            Account(
                id=admin, login="refund-ci-" + admin.hex, password_hash="fixture-only", active=True
            )
        )
        db.add(
            Creator(id=owner, telegram_id=int(owner.hex[:13], 16), display_name="Refund fixture")
        )
        await db.flush()
        db.add(
            Session(
                token_hash=token_digest(token),
                account_id=admin,
                expires_at=now + timedelta(hours=1),
            )
        )
    async with sessions() as db:
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
    version = template.published_version

    draft = await create(
        InvitationCreate.model_validate(
            {
                "template_id": "meeting",
                "template_version": version,
                "content": {"recipient": "Refund fixture", "message": "Synthetic", "theme": "rose"},
            }
        ),
        CreatorView(id=owner, display_name="Refund fixture", username=None),
    )
    async with sessions() as db, db.begin():
        invitation = await db.get(Invitation, draft.id)
        order = PaymentOrder(
            id=order_id,
            invitation_id=draft.id,
            creator_id=owner,
            invitation_revision=draft.revision,
            amount_minor=40000,
            label="Fixture",
            mode="yookassa_test",
            shop_id=SHOP,
            return_url="https://example.invalid/account",
            status="creating",
            created_at=now,
            updated_at=now,
        )
        db.add(order)
        await db.flush()
        data = mock_payment(order, "succeeded")
        data.id = payment_id
        data.recipient.account_id = SHOP
        await apply(db, order, invitation, data)
    return order_id, payment_id, draft.id, token


def check(response: httpx.Response, expected: int) -> dict[str, object]:
    assert response.status_code == expected, (response.status_code, response.text[:200])
    return cast(dict[str, object], response.json())


async def main():
    if (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) != (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    ):
        raise SystemExit("Isolated synthetic stack required")
    order_id, payment_id, invitation_id, token = await fixture()
    origin = settings.auth_origins.split(",")[0].strip()
    refund_id = uuid4()
    keys: list[UUID] = []
    settled = False
    refund_status: Literal["pending", "succeeded", "canceled"] = "pending"

    async def fake_payment(
        method: str, order: PaymentOrder, provider_id: UUID | None, **_: object
    ) -> ProviderPayment:
        assert method == "GET" and provider_id == payment_id
        data = mock_payment(order, "succeeded")
        data.id = payment_id
        data.recipient.account_id = SHOP
        if settled:
            data.refunded_amount = Amount(value="400.00", currency="RUB")
        return data

    def refund_data():
        return ProviderRefund(
            id=refund_id,
            payment_id=payment_id,
            status=refund_status,
            amount=Amount(value="400.00", currency="RUB"),
        )

    async def fake_create(order: PaymentOrder, key: UUID, **_: object) -> ProviderRefund:
        assert order.id == order_id
        keys.append(key)
        if len(keys) == 1:
            raise ProviderUnavailable("synthetic timeout")
        return refund_data()

    async def fake_fetch(key: UUID, **_: object) -> ProviderRefund:
        assert key == refund_id
        return refund_data()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url=origin,
        headers={"Origin": origin},
        cookies={COOKIE: token},
    ) as client:
        path = f"/api/admin/finance/orders/{order_id}/test-refund"
        check(await client.post(path, json={"confirm": True}), 404)
        with (
            patch.multiple(
                settings,
                payment_mode="yookassa_test",
                payment_test_refunds_enabled=True,
                yookassa_shop_id=SHOP,
                yookassa_secret_key="test_fixture",
                payment_return_origin="https://example.invalid",
            ),
            patch("app.payments.refund_service.call", fake_payment),
            patch("app.payments.refund_service.create_test_refund", fake_create),
            patch("app.payments.refund_service.fetch_refund", fake_fetch),
        ):
            check(
                await client.post(
                    path, json={"confirm": True}, headers={"Origin": "https://other.invalid"}
                ),
                403,
            )
            check(await client.post(path, json={"confirm": False}), 422)
            check(await client.post(path, json={"confirm": True}), 503)
            async with sessions() as db:
                intent = await db.scalar(
                    select(RefundOperation).where(RefundOperation.order_id == order_id)
                )
                assert intent is not None and intent.status == "creating" and intent.id == keys[0]
            first = check(await client.post(path, json={"confirm": True}), 200)
            assert first["status"] == "pending" and first["refunded_minor"] == 0
            assert len(keys) == 2 and keys[0] == keys[1]
            responses = await asyncio.gather(
                *(client.post(path, json={"confirm": True}) for _ in range(3))
            )
            assert all(check(r, 200)["id"] == first["id"] for r in responses)
            assert len(keys) == 2
            notice = {
                "event": "refund.succeeded",
                "object": {"id": str(refund_id), "payment_id": str(payment_id)},
            }
            check(await client.post("/api/payments/webhook", json=notice), 409)
            refund_status = "succeeded"
            check(await client.post("/api/payments/webhook", json=notice), 503)
            async with sessions() as db:
                invitation = await db.get(Invitation, invitation_id)
                assert invitation is not None and invitation.status == "published"
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(FinanceEvent)
                        .where(FinanceEvent.order_id == order_id, FinanceEvent.kind == "refund")
                    )
                    == 0
                )
            settled = True
            for _ in range(3):
                check(await client.post("/api/payments/webhook", json=notice), 200)
            final = check(await client.post(path, json={"confirm": True}), 200)
            assert (
                final["status"] == "succeeded"
                and final["refunded_minor"] == 40000
                and final["id"] == first["id"]
            )
            assert len(keys) == 2
    async with sessions() as db:
        invitation = await db.get(Invitation, invitation_id)
        assert invitation is not None and invitation.status == "revoked"
        events = list(
            await db.scalars(select(FinanceEvent).where(FinanceEvent.order_id == order_id))
        )
        assert sorted((event.kind, event.amount_minor) for event in events) == [
            ("capture", 40000),
            ("refund", 40000),
        ]
    await engine.dispose()
    print(
        "PROVIDER_REFUND_SMOKE_PASS: stable key after timeout, 3 parallel retries, 3 duplicate webhooks, one refund ledger event, access revoked",
        flush=True,
    )


if __name__ == "__main__":
    asyncio.run(main())
