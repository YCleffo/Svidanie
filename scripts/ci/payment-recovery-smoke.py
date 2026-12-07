"""Recovery from lost provider response, stale review and untrusted webhook hints."""

import asyncio
from datetime import UTC, datetime, timedelta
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
from app.payments.contracts import ProviderPayment
from app.payments.models import FinanceEvent, PaymentOrder
from app.payments.provider import ProviderUnavailable, mock_payment
from app.payments.service import reconcile

SHOP = "synthetic-recovery-shop"


async def main() -> None:
    assert settings.deployment_mode == "local"
    assert (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) == (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    )
    owner_id = uuid4()
    owner = CreatorView(id=owner_id, display_name="Recovery fixture", username=None)
    async with sessions() as db, db.begin():
        db.add(
            Creator(
                id=owner_id, telegram_id=int(owner_id.hex[:13], 16), display_name="Recovery fixture"
            )
        )
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
        version = template.published_version

    async def fixture(age: timedelta) -> tuple[UUID, UUID]:
        draft = await create(
            InvitationCreate.model_validate(
                {
                    "template_id": "meeting",
                    "template_version": version,
                    "content": {"recipient": "Fixture", "message": "Synthetic", "theme": "rose"},
                }
            ),
            owner,
        )
        ident = uuid4()
        now = datetime.now(UTC) - age
        async with sessions() as db, db.begin():
            db.add(
                PaymentOrder(
                    id=ident,
                    invitation_id=draft.id,
                    creator_id=owner.id,
                    invitation_revision=draft.revision,
                    amount_minor=40000,
                    label="Recovery fixture",
                    mode="yookassa_test",
                    shop_id=SHOP,
                    return_url="https://example.invalid/account",
                    status="creating",
                    created_at=now,
                    updated_at=now,
                )
            )
        return ident, draft.id

    first, draft_id = await fixture(timedelta(minutes=1))
    old, old_draft = await fixture(timedelta(hours=24))
    manual, manual_draft = await fixture(timedelta(hours=24))
    payment_ids = {first: uuid4(), old: uuid4(), manual: uuid4()}
    token, admin_id = new_token(), uuid4()
    async with sessions() as db, db.begin():
        db.add(
            Account(
                id=admin_id,
                login="recover-ci-" + admin_id.hex,
                password_hash="fixture-only",
                active=True,
            )
        )
        await db.flush()
        db.add(
            Session(
                token_hash=token_digest(token),
                account_id=admin_id,
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
        )
    methods: list[tuple[str, UUID]] = []
    bad_amount = False
    fail = False

    async def fake_call(
        method: str, order: PaymentOrder, payment_id: UUID | None = None, **_: object
    ) -> ProviderPayment:
        methods.append((method, order.id))
        if method == "POST":
            raise ProviderUnavailable("synthetic lost response")
        assert method == "GET"
        if fail:
            raise ProviderUnavailable("synthetic network outage")
        data = mock_payment(order, "succeeded")
        data.id = payment_ids[order.id]
        data.recipient.account_id = SHOP
        if bad_amount:
            data.amount.value = "1.00"
        assert data.id == payment_id
        return data

    def notice(order_id: UUID) -> dict[str, object]:
        return {
            "event": "payment.succeeded",
            "object": {"id": str(payment_ids[order_id]), "metadata": {"order_id": str(order_id)}},
        }

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=settings.auth_origins.split(",")[0]
    ) as client:
        with (
            patch.multiple(
                settings,
                payment_mode="yookassa_test",
                yookassa_shop_id=SHOP,
                yookassa_secret_key="test_fixture",
                payment_return_origin="https://example.invalid",
            ),
            patch("app.payments.service.call", fake_call),
            patch("app.payments.finance_router.call", fake_call),
        ):
            from fastapi import HTTPException

            try:
                await reconcile(first, owner.id)
            except HTTPException as error:
                assert error.status_code == 503
            else:
                raise AssertionError("Lost response must remain unconfirmed")
            assert (await reconcile(old, owner.id)).status == "review"
            assert methods == [("POST", first)]
            path = "/api/payments/webhook"
            bad_amount = True
            assert (await client.post(path, json=notice(first))).status_code == 409
            async with sessions() as db:
                row = await db.get(PaymentOrder, first)
                assert row is not None and row.provider_id is None and row.status == "creating"
            bad_amount = False
            fail = True
            assert (await client.post(path, json=notice(first))).status_code == 503
            fail = False
            results = await asyncio.gather(
                *(client.post(path, json=notice(first)) for _ in range(4))
            )
            assert all(result.status_code == 200 for result in results)
            assert (await client.post(path, json=notice(old))).status_code == 200
            assert (await reconcile(old, owner.id)).status == "succeeded"
            assert (await reconcile(manual, owner.id)).status == "review"
            recovery = f"/api/admin/finance/orders/{manual}/recover"
            payload = {"provider_id": str(payment_ids[manual]), "confirm": True}
            origin = settings.auth_origins.split(",")[0]
            assert (
                await client.post(recovery, json=payload, headers={"Origin": origin})
            ).status_code == 401
            client.cookies.set(COOKIE, token)
            assert (
                await client.post(
                    recovery, json=payload, headers={"Origin": "https://other.invalid"}
                )
            ).status_code == 403
            bad_amount = True
            assert (
                await client.post(recovery, json=payload, headers={"Origin": origin})
            ).status_code == 409
            bad_amount = False
            for _ in range(2):
                result = await client.post(recovery, json=payload, headers={"Origin": origin})
                assert result.status_code == 200 and result.json()["status"] == "succeeded", (
                    result.text
                )
            assert sum(method == "POST" for method, _ in methods) == 1
            async with sessions() as db:
                for ident, invitation_id in (
                    (first, draft_id),
                    (old, old_draft),
                    (manual, manual_draft),
                ):
                    row = await db.get(PaymentOrder, ident)
                    invitation = await db.get(Invitation, invitation_id)
                    assert (
                        row is not None
                        and row.status == "succeeded"
                        and row.provider_id == payment_ids[ident]
                    )
                    assert (
                        invitation is not None
                        and invitation.status == "published"
                        and invitation.token
                    )
                    assert (
                        await db.scalar(
                            select(func.count())
                            .select_from(FinanceEvent)
                            .where(FinanceEvent.order_id == ident, FinanceEvent.kind == "capture")
                        )
                        == 1
                    )
                before = len(methods)
            unknown = {
                "event": "payment.succeeded",
                "object": {"id": str(uuid4()), "metadata": {"order_id": str(uuid4())}},
            }
            assert (await client.post(path, json=unknown)).status_code == 200
            assert len(methods) == before
    await engine.dispose()
    print(
        "R6_RECOVERY_PASS: lost response, 23h cutoff, bad amount, outage, duplicate webhooks, one capture, unknown hint, authenticated manual recovery"
    )


if __name__ == "__main__":
    asyncio.run(main())
