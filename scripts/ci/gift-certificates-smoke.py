"""Gift purchase, concurrent redemption and refund on disposable mock database."""

import asyncio
from collections.abc import Awaitable
from uuid import uuid4

from fastapi import HTTPException, Response
from sqlalchemy import func, select

from app.auth.router import sessions
from app.auth.security import token_digest
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate
from app.invitations.models import Invitation
from app.invitations.router import create
from app.payments.contracts import Checkout
from app.payments.gifts import (
    GiftCheckout,
    GiftRedeem,
    GiftRedemption,
    buy_gift,
    issue_code,
    list_gifts,
    redeem,
)
from app.payments.ledger import record_refund
from app.payments.models import FinanceEvent, GiftCertificate, PaymentOrder, Tariff
from app.payments.refund_service import locked_order
from app.payments.service import checkout, reconcile


async def expect_status(operation: Awaitable[object], status: int) -> None:
    try:
        await operation
    except HTTPException as error:
        assert error.status_code == status, (error.status_code, status)
    else:
        raise AssertionError(f"Expected HTTP {status}")


async def main() -> None:
    assert settings.deployment_mode == "local"
    assert settings.payment_mode == "mock" and settings.payment_test_guard == "isolated-ci-only"
    assert settings.telegram_bot_token == "synthetic-test-token"
    identities = [uuid4(), uuid4(), uuid4()]
    owners = [
        CreatorView(id=ident, display_name="Gift fixture", username=None) for ident in identities
    ]
    buyer, first, second = owners
    async with sessions() as db, db.begin():
        for ident in identities:
            db.add(
                Creator(id=ident, telegram_id=int(ident.hex[:13], 16), display_name="Gift fixture")
            )
        template = await db.get(Template, "meeting")
        tariff = await db.get(Tariff, 1)
        addon = await db.get(Tariff, 3)
        assert template is not None and template.published_version is not None
        assert tariff is not None and tariff.enabled and addon is not None and addon.enabled
        version, revision, amount, addon_revision = (
            template.published_version,
            tariff.revision,
            tariff.amount_minor,
            addon.revision,
        )

    async def draft(owner: CreatorView, code: str) -> GiftRedeem:
        row = await create(
            InvitationCreate.model_validate(
                {
                    "template_id": "meeting",
                    "template_version": version,
                    "content": {"recipient": "Fixture", "message": "Gift", "theme": "rose"},
                }
            ),
            owner,
        )
        return GiftRedeem(code=code, invitation_id=row.id, revision=row.revision)

    payload = GiftCheckout(order_id=uuid4(), tariff_revision=revision)
    order = await buy_gift(payload, buyer, Response())
    assert (
        order.invitation_id is None
        and order.amount_minor == amount
        and order.product == "gift_certificate"
    )
    await expect_status(issue_code(order.id, buyer, Response()), 409)
    await expect_status(buy_gift(payload, first, Response()), 409)
    again = await buy_gift(payload, buyer, Response())
    assert order.id == again.id
    await expect_status(
        buy_gift(GiftCheckout(order_id=uuid4(), tariff_revision=revision), buyer, Response()), 409
    )
    assert (await reconcile(order.id, buyer.id, simulated="succeeded")).status == "succeeded"
    await expect_status(issue_code(order.id, first, Response()), 404)
    old = await issue_code(order.id, buyer, Response())
    current = await issue_code(order.id, buyer, Response())
    assert old.code != current.code
    a, b = await draft(first, current.code), await draft(second, current.code)
    await expect_status(redeem(a.model_copy(update={"code": old.code}), first, Response()), 422)
    await expect_status(redeem(a, second, Response()), 404)
    results = await asyncio.gather(
        redeem(a, first, Response()), redeem(b, second, Response()), return_exceptions=True
    )
    successes = [
        (i, result) for i, result in enumerate(results) if isinstance(result, GiftRedemption)
    ]
    failures = [result for result in results if isinstance(result, HTTPException)]
    assert len(successes) == len(failures) == 1 and failures[0].status_code == 422
    index, result = successes[0]
    winner, request = (first, a) if index == 0 else (second, b)
    assert (await redeem(request, winner, Response())).invitation_id == result.invitation_id
    await expect_status(issue_code(order.id, buyer, Response()), 409)
    assert (await list_gifts(first, Response())).total == 0
    assert (await list_gifts(buyer, Response())).items[0].status == "redeemed"
    async with sessions() as db:
        gift = await db.get(GiftCertificate, order.id)
        invitation = await db.get(Invitation, result.invitation_id)
        stored_order = await db.get(PaymentOrder, order.id)
        assert gift is not None and gift.code_hash == token_digest(current.code)
        assert invitation is not None and invitation.status == "published" and invitation.token
        assert (
            stored_order is not None
            and stored_order.creator_id == buyer.id
            and stored_order.invitation_id is None
        )
        assert (
            await db.scalar(
                select(func.count())
                .select_from(FinanceEvent)
                .where(FinanceEvent.order_id == order.id, FinanceEvent.kind == "capture")
            )
            == 1
        )
        addon_payload = Checkout(
            invitation_id=invitation.id,
            revision=invitation.revision,
            tariff_revision=addon_revision,
            product="extend30",
        )
    renewal = await checkout(addon_payload, winner.id, miniapp=False)
    assert (await reconcile(renewal.id, winner.id, simulated="succeeded")).status == "succeeded"
    async with sessions() as db, db.begin():
        paid, invitation = await locked_order(db, renewal.id)
        await record_refund(db, paid, invitation, paid.amount_minor, "mock")
    async with sessions() as db:
        invitation = await db.get(Invitation, result.invitation_id)
        assert invitation is not None and invitation.expires_at == result.expires_at
    async with sessions() as db, db.begin():
        paid, invitation = await locked_order(db, order.id)
        await record_refund(db, paid, invitation, paid.amount_minor, "mock")
    async with sessions() as db:
        invitation = await db.get(Invitation, result.invitation_id)
        assert invitation is not None and invitation.status == "revoked"
    await expect_status(redeem(request, winner, Response()), 422)
    assert (await list_gifts(buyer, Response())).items[0].status == "revoked"
    await engine.dispose()
    print(
        "R4_GIFT_PASS: purchase, code rotation, ownership, concurrent redemption, idempotency, renewal, refund"
    )


if __name__ == "__main__":
    asyncio.run(main())
