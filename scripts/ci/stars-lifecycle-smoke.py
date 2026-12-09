"""Stars payment lifecycle with synthetic Bot API and disposable PostgreSQL."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import httpx
from aiogram.types import LabeledPrice
from sqlalchemy import func, select

from app.auth.bootstrap import create
from app.auth.router import sessions
from app.auth.security import new_token, token_digest
from app.config import settings
from app.db import engine
from app.identity.models import Creator, CreatorSession
from app.identity.router import COOKIE
from app.invitations.models import Invitation
from app.main import app
from app.payments.addons import payment_summaries
from app.payments.models import FinanceEvent, PaymentOrder, Promotion
from app.payments.stars_models import StarsPayment, StarsTariff
from app.payments.stars_provider import invoice_payload
from app.payments.stars_service import precheckout, refund_update, settle


class FakeBot:
    refunds = 0
    invoices = 0

    def __init__(self, token: str):
        assert token == "synthetic-test-token"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args: object):
        return None

    async def create_invoice_link(
        self,
        *,
        title: str,
        description: str,
        payload: str,
        currency: str,
        prices: list[LabeledPrice],
        provider_token: str,
    ) -> str:
        assert title and description and payload.startswith("loventra:xtr:")
        assert currency == "XTR" and provider_token == ""
        assert len(prices) == 1 and prices[0].amount in (120, 45, 225)
        FakeBot.invoices += 1
        return "https://t.me/$synthetic-invoice"

    async def refund_star_payment(
        self, *, user_id: int, telegram_payment_charge_id: str, request_timeout: int
    ) -> bool:
        assert user_id == 910001 and telegram_payment_charge_id == "charge-publication"
        assert request_timeout == 12
        FakeBot.refunds += 1
        return True


async def seed(user_id: int) -> tuple[str, Invitation]:
    token = new_token()
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        creator = Creator(telegram_id=user_id, display_name="Synthetic user", username=None)
        db.add(creator)
        await db.flush()
        db.add(
            CreatorSession(
                token_hash=token_digest(token),
                creator_id=creator.id,
                miniapp=True,
                expires_at=now + timedelta(days=1),
            )
        )
        row = Invitation(
            id=uuid4(),
            creator_id=creator.id,
            template_id="synthetic",
            template_version=1,
            snapshot={},
            content={},
            status="draft",
            revision=1,
            created_at=now,
            notify_attempts=0,
        )
        db.add(row)
    return token, row


async def main() -> None:
    assert settings.postgres_db.startswith("lovrenta_r10_test_")
    settings.telegram_auth_enabled = True
    settings.telegram_bot_token = "synthetic-test-token"
    settings.payment_mode = "disabled"
    settings.telegram_stars_refunds_enabled = True
    await create("stars-lifecycle-admin", "test-only-stars-password")
    token, draft = await seed(910001)
    other_token, other_draft = await seed(910002)
    premium_token, premium_draft = await seed(910003)
    tariff_revisions: dict[str, int] = {}
    async with sessions() as db, db.begin():
        db.add(
            Promotion(
                code="STAR-CI",
                percent=25,
                max_uses=1,
                scope="test",
                enabled=True,
                expires_at=None,
                revision=1,
            )
        )
        for product, price in [("publication", 120), ("extend30", 45), ("premium", 300)]:
            row = await db.get(StarsTariff, product)
            assert row is not None
            row.enabled, row.amount_xtr = True, price
            tariff_revisions[product] = row.revision
    headers = {"Origin": "http://test"}
    transport = httpx.ASGITransport(app=app)
    async with (
        httpx.AsyncClient(
            transport=transport, base_url="http://test", cookies={COOKIE: token}
        ) as user,
        httpx.AsyncClient(
            transport=transport, base_url="http://test", cookies={COOKIE: other_token}
        ) as other,
        httpx.AsyncClient(transport=transport, base_url="http://test") as admin,
    ):
        payload = {
            "invitation_id": str(draft.id),
            "revision": 1,
            "tariff_revision": tariff_revisions["publication"],
            "currency": "XTR",
        }
        assert (
            await user.post("/api/payments/checkout", json=payload, headers=headers)
        ).status_code == 403
        assert (
            await admin.post(
                "/api/auth/login",
                json={"login": "stars-lifecycle-admin", "password": "test-only-stars-password"},
                headers=headers,
            )
        ).status_code == 200
        with (
            patch("app.payments.service.stars_enabled", return_value=True),
            patch("app.payments.gifts.stars_enabled", return_value=True),
            patch("app.payments.stars_service.enabled", return_value=True),
            patch("app.payments.stars_refund.enabled", return_value=True),
            patch(
                "app.payments.stars_service.make_bot", lambda: FakeBot(settings.telegram_bot_token)
            ),
            patch(
                "app.payments.stars_refund.make_bot", lambda: FakeBot(settings.telegram_bot_token)
            ),
        ):
            assert (
                await other.post("/api/payments/checkout", json=payload, headers=headers)
            ).status_code == 404
            assert (
                await user.post(
                    "/api/payments/checkout", json={**payload, "currency": "RUB"}, headers=headers
                )
            ).status_code == 409
            response = await user.post("/api/payments/checkout", json=payload, headers=headers)
            assert response.status_code == 200, response.text
            order = response.json()
            assert order["mode"] == "telegram_stars" and order["amount_minor"] == 120
            assert order["status"] == "pending"
            order_id = order["id"]
            from uuid import UUID

            invoice = invoice_payload(UUID(order_id))
            again = await user.post("/api/payments/checkout", json=payload, headers=headers)
            assert again.json()["id"] == order_id and FakeBot.invoices == 1
            assert (
                await other.post(f"/api/payments/orders/{order_id}/refresh", headers=headers)
            ).status_code == 404
            assert not await precheckout(
                query_id="wrong-user", user_id=910002, payload=invoice, currency="XTR", amount=120
            )
            assert not await precheckout(
                query_id="wrong-amount", user_id=910001, payload=invoice, currency="XTR", amount=119
            )
            assert not await precheckout(
                query_id="wrong-currency",
                user_id=910001,
                payload=invoice,
                currency="RUB",
                amount=120,
            )
            assert await precheckout(
                query_id="query1", user_id=910001, payload=invoice, currency="XTR", amount=120
            )
            assert await precheckout(
                query_id="query1", user_id=910001, payload=invoice, currency="XTR", amount=120
            )
            assert not await precheckout(
                query_id="query2", user_id=910001, payload=invoice, currency="XTR", amount=120
            )
            async with sessions() as db:
                row = await db.get(Invitation, draft.id)
                assert row is not None and row.status == "draft"
            assert await settle(
                user_id=910001,
                payload=invoice,
                currency="XTR",
                amount=120,
                charge_id="charge-publication",
            )
            assert await settle(
                user_id=910001,
                payload=invoice,
                currency="XTR",
                amount=120,
                charge_id="charge-publication",
            )
            async with sessions() as db:
                row = await db.get(Invitation, draft.id)
                assert row is not None and row.status == "published" and row.revision == 2
                expiry = row.expires_at
                assert expiry is not None
            addon = await user.post(
                "/api/payments/checkout",
                json={
                    **payload,
                    "revision": 2,
                    "product": "extend30",
                    "tariff_revision": tariff_revisions["extend30"],
                },
                headers=headers,
            )
            assert addon.status_code == 200, addon.text
            addon_invoice = invoice_payload(UUID(addon.json()["id"]))
            assert await precheckout(
                query_id="addon", user_id=910001, payload=addon_invoice, currency="XTR", amount=45
            )
            assert await settle(
                user_id=910001,
                payload=addon_invoice,
                currency="XTR",
                amount=45,
                charge_id="charge-addon",
            )
            async with sessions() as db:
                row = await db.get(Invitation, draft.id)
                assert row is not None and row.expires_at == expiry + timedelta(days=30)
            assert (
                await refund_update(
                    payload=addon_invoice, currency="XTR", amount=45, charge_id="charge-addon"
                )
                == 45
            )
            assert (
                await refund_update(
                    payload=addon_invoice, currency="XTR", amount=45, charge_id="charge-addon"
                )
                == 45
            )
            async with sessions() as db:
                row = await db.get(Invitation, draft.id)
                assert row is not None and row.expires_at == expiry
            path = f"/api/admin/finance/orders/{order_id}/stars-refund"
            assert (
                await user.post(path, json={"confirm": True}, headers=headers)
            ).status_code == 401
            refunded = await admin.post(path, json={"confirm": True}, headers=headers)
            assert refunded.status_code == 200, refunded.text
            assert refunded.json() == {"status": "succeeded", "refunded_xtr": 120}
            assert (await admin.post(path, json={"confirm": True}, headers=headers)).json()[
                "refunded_xtr"
            ] == 120
            assert FakeBot.refunds == 1
            async with sessions() as db:
                row = await db.get(Invitation, draft.id)
                assert row is not None and row.status == "revoked"
                assert await db.scalar(select(func.count()).select_from(FinanceEvent)) == 4
                payment = await db.get(StarsPayment, UUID(order_id))
                assert payment is not None and payment.refunded_at is not None
            report = await admin.get("/api/admin/analytics")
            assert report.status_code == 200, report.text
            data = report.json()
            assert data["stars_xtr"] == 165 and data["stars_refunded_xtr"] == 165
            assert data["live_minor"] == 0 and data["test_minor"] == 0
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test", cookies={COOKIE: premium_token}
            ) as premium:
                request = {
                    "invitation_id": str(premium_draft.id),
                    "revision": 1,
                    "tariff_revision": tariff_revisions["premium"],
                    "currency": "XTR",
                    "publication_tier": "premium",
                    "promo_code": "STAR-CI",
                }
                quote = await premium.post("/api/payments/quote", json=request, headers=headers)
                assert quote.status_code == 200 and quote.json()["amount_minor"] == 225, quote.text
                paid = await premium.post(
                    "/api/payments/checkout",
                    json={**request, "expected_amount_minor": 225},
                    headers=headers,
                )
                assert paid.status_code == 200 and paid.json()["publication_tier"] == "premium", (
                    paid.text
                )
                premium_id = UUID(paid.json()["id"])
                premium_invoice = invoice_payload(premium_id)
                assert await precheckout(
                    query_id="premium-query",
                    user_id=910003,
                    payload=premium_invoice,
                    currency="XTR",
                    amount=225,
                )
                async with sessions() as db, db.begin():
                    row = await db.get(PaymentOrder, premium_id)
                    payment = await db.get(StarsPayment, premium_id)
                    assert row is not None and payment is not None
                    row.created_at = datetime.now(UTC) - timedelta(minutes=31)
                    payment.accepted_at = row.created_at
                refresh = await premium.post(
                    f"/api/payments/orders/{premium_id}/refresh", headers=headers
                )
                assert (
                    refresh.status_code == 200
                    and refresh.json()["status"] == "review"
                    and refresh.json()["confirmation_url"] is None
                )
                for _ in range(2):
                    assert await settle(
                        user_id=910003,
                        payload=premium_invoice,
                        currency="XTR",
                        amount=225,
                        charge_id="charge-premium",
                    )
                async with sessions() as db:
                    row = await db.get(Invitation, premium_draft.id)
                    order_row = await db.get(PaymentOrder, premium_id)
                    assert (
                        row is not None
                        and order_row is not None
                        and row.expires_at == order_row.updated_at + timedelta(days=90)
                    )
                    assert (await payment_summaries(db, [premium_draft.id]))[premium_draft.id][
                        0
                    ] == 3
                assert (
                    await refund_update(
                        payload=premium_invoice,
                        currency="XTR",
                        amount=225,
                        charge_id="charge-premium",
                    )
                    == 225
                )
                async with sessions() as db:
                    row = await db.get(Invitation, premium_draft.id)
                    assert (
                        row is not None
                        and row.status == "revoked"
                        and (await payment_summaries(db, [premium_draft.id]))[premium_draft.id][0]
                        == 0
                    )
            gift_id = uuid4()
            gift_request = {
                "order_id": str(gift_id),
                "tariff_revision": tariff_revisions["publication"],
                "currency": "XTR",
            }
            gift_order = await user.post(
                "/api/payments/gifts/checkout", json=gift_request, headers=headers
            )
            assert (
                gift_order.status_code == 200 and gift_order.json()["product"] == "gift_certificate"
            ), gift_order.text
            gift_invoice = invoice_payload(gift_id)
            code_path = f"/api/payments/gifts/{gift_id}/code"
            assert (await user.post(code_path, headers=headers)).status_code == 409
            assert await precheckout(
                query_id="gift-query",
                user_id=910001,
                payload=gift_invoice,
                currency="XTR",
                amount=120,
            )
            assert await settle(
                user_id=910001,
                payload=gift_invoice,
                currency="XTR",
                amount=120,
                charge_id="charge-gift",
            )
            assert (await other.post(code_path, headers=headers)).status_code == 404
            code_response = await user.post(code_path, headers=headers)
            assert code_response.status_code == 200, code_response.text
            redemption = {
                "code": code_response.json()["code"],
                "invitation_id": str(other_draft.id),
                "revision": 1,
            }
            for _ in range(2):
                result = await other.post(
                    "/api/payments/gifts/redeem", json=redemption, headers=headers
                )
                assert result.status_code == 200, result.text
            assert (
                await refund_update(
                    payload=gift_invoice, currency="XTR", amount=120, charge_id="charge-gift"
                )
                == 120
            )
            async with sessions() as db:
                row = await db.get(Invitation, other_draft.id)
                assert row is not None and row.status == "revoked"
                assert await db.scalar(select(func.count()).select_from(FinanceEvent)) == 8
            print(
                "R6_STARS_PRODUCTS_PASS: Premium discount, late receipt, duplicate settlement, credits, gift purchase/redemption/refund"
            )
    await engine.dispose()
    print(
        "R10_B_PASS: order, ACL, precheckout, verified settlement, idempotency, renewal, refund, revocation and separate XTR accounting"
    )


if __name__ == "__main__":
    asyncio.run(main())
