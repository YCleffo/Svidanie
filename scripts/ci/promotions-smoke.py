"""Discount reservation on the isolated mock payment database; no external payment calls."""

import asyncio
from collections.abc import Awaitable
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.auth.router import sessions
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate
from app.invitations.models import Invitation
from app.invitations.router import create
from app.payments.contracts import Checkout, OrderView
from app.payments.ledger import capture, record_refund
from app.payments.models import PaymentOrder, Promotion, Tariff
from app.payments.promos import usage
from app.payments.refund_service import locked_order
from app.payments.service import checkout, preview_checkout, reconcile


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
    owner_ids = [uuid4(), uuid4()]
    code = "CI-" + uuid4().hex[:16].upper()
    async with sessions() as db, db.begin():
        for ident in owner_ids:
            db.add(
                Creator(id=ident, telegram_id=int(ident.hex[:13], 16), display_name="Promo fixture")
            )
        template = await db.get(Template, "meeting")
        tariff = await db.get(Tariff, 1)
        assert (
            template is not None and template.published_version is not None and tariff is not None
        )
        version, revision, original = (
            template.published_version,
            tariff.revision,
            tariff.amount_minor,
        )
        assert tariff.enabled and original > 100
        db.add(
            Promotion(
                code=code,
                percent=25,
                max_uses=1,
                scope="test",
                enabled=True,
                expires_at=None,
                revision=1,
            )
        )

    async def draft(owner_id: UUID) -> Checkout:
        owner = CreatorView(id=owner_id, display_name="Promo fixture", username=None)
        row = await create(
            InvitationCreate.model_validate(
                {
                    "template_id": "meeting",
                    "template_version": version,
                    "content": {"recipient": "Fixture", "message": "Promotion", "theme": "rose"},
                }
            ),
            owner,
        )
        return Checkout(
            invitation_id=row.id, revision=row.revision, tariff_revision=revision, promo_code=code
        )

    first, second = [await draft(ident) for ident in owner_ids]
    await expect_status(preview_checkout(first, owner_ids[1], miniapp=False), 404)
    quotes = await asyncio.gather(
        preview_checkout(first, owner_ids[0], miniapp=False),
        preview_checkout(second, owner_ids[1], miniapp=False),
    )
    assert quotes[0] == quotes[1] and quotes[0].original_amount_minor == original
    amount = max(100, original - original * 25 // 100)
    assert quotes[0].amount_minor == amount
    await expect_status(
        checkout(
            first.model_copy(update={"expected_amount_minor": amount - 1}),
            owner_ids[0],
            miniapp=False,
        ),
        409,
    )
    payloads = [
        item.model_copy(update={"expected_amount_minor": amount}) for item in (first, second)
    ]
    outcomes = await asyncio.gather(
        *(
            checkout(item, ident, miniapp=False)
            for item, ident in zip(payloads, owner_ids, strict=True)
        ),
        return_exceptions=True,
    )
    successes = [(i, result) for i, result in enumerate(outcomes) if isinstance(result, OrderView)]
    failures = [result for result in outcomes if isinstance(result, HTTPException)]
    assert len(successes) == len(failures) == 1 and failures[0].status_code == 422
    index, order = successes[0]
    other = 1 - index
    assert (
        order.amount_minor == amount
        and order.original_amount_minor == original
        and order.promo_code == code
    )
    again = await checkout(payloads[index], owner_ids[index], miniapp=False)
    assert again.id == order.id and again.amount_minor == amount
    assert (await reconcile(order.id, owner_ids[index], simulated="canceled")).status == "canceled"
    order = await checkout(payloads[other], owner_ids[other], miniapp=False)
    assert order.amount_minor == amount
    assert (
        await reconcile(order.id, owner_ids[other], simulated="succeeded")
    ).status == "succeeded"
    extra = await draft(owner_ids[other])
    await expect_status(preview_checkout(extra, owner_ids[other], miniapp=False), 422)
    # Simulate a verified capture that could not fulfill the order, then a full refund.
    review_code = code + "-R"
    async with sessions() as db, db.begin():
        db.add(
            Promotion(
                code=review_code,
                percent=25,
                max_uses=1,
                scope="test",
                enabled=True,
                expires_at=None,
                revision=1,
            )
        )
    review_request = extra.model_copy(
        update={"promo_code": review_code, "expected_amount_minor": amount}
    )
    review_order = await checkout(review_request, owner_ids[other], miniapp=False)
    async with sessions() as db, db.begin():
        held, invitation = await locked_order(db, review_order.id)
        held.status = "review"
        capture(db, held)
        await db.flush()
        await record_refund(db, held, invitation, held.amount_minor, "mock")
        assert held.status == "canceled" and held.benefits_revoked
    async with sessions() as db:
        assert await usage(db, review_code) == 1
        held = await db.get(PaymentOrder, review_order.id)
        invitation = await db.get(Invitation, extra.invitation_id)
        assert held is not None and held.status == "canceled"
        assert invitation is not None and invitation.status == "draft"
    await expect_status(preview_checkout(review_request, owner_ids[other], miniapp=False), 422)
    replacement = await checkout(
        extra.model_copy(update={"promo_code": None, "expected_amount_minor": None}),
        owner_ids[other],
        miniapp=False,
    )
    assert replacement.id != review_order.id and replacement.amount_minor == original
    await engine.dispose()
    print(
        "R3_PROMOTION_PASS: quote, ownership, stale amount, concurrent last use, retry, cancellation, capture"
    )


if __name__ == "__main__":
    asyncio.run(main())
