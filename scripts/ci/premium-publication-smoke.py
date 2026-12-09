"""Premium publication: isolated mock price, entitlement and refund regression."""

import asyncio
from collections.abc import Awaitable
from datetime import timedelta
from uuid import uuid4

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
from app.payments.addons import consume_credit, payment_summaries
from app.payments.contracts import Checkout
from app.payments.ledger import record_refund
from app.payments.models import Tariff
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
    owner_id = uuid4()
    owner = CreatorView(id=owner_id, display_name="Premium fixture", username=None)
    async with sessions() as db, db.begin():
        db.add(
            Creator(
                id=owner_id, telegram_id=int(owner_id.hex[:13], 16), display_name="Premium fixture"
            )
        )
        template = await db.get(Template, "meeting")
        price = await db.get(Tariff, 6)
        renewal = await db.get(Tariff, 3)
        assert template is not None and template.published_version is not None
        assert price is not None and not price.enabled and renewal is not None and renewal.enabled
        version, revision, amount, renewal_revision = (
            template.published_version,
            price.revision,
            price.amount_minor,
            renewal.revision,
        )
    row = await create(
        InvitationCreate.model_validate(
            {
                "template_id": "meeting",
                "template_version": version,
                "content": {"recipient": "Fixture", "message": "Premium", "theme": "rose"},
            }
        ),
        owner,
    )
    request = Checkout(
        invitation_id=row.id,
        revision=row.revision,
        tariff_revision=revision,
        publication_tier="premium",
    )
    await expect_status(checkout(request, owner.id, miniapp=False), 409)
    async with sessions() as db, db.begin():
        price = await db.get(Tariff, 6)
        assert price is not None
        price.enabled = True
    order = await checkout(request, owner.id, miniapp=False)
    assert order.amount_minor == amount and order.publication_tier == "premium"
    assert order.extension_days == 90 and order.edit_credits == 3
    assert (await checkout(request, owner.id, miniapp=False)).id == order.id
    await expect_status(
        checkout(
            request.model_copy(update={"publication_tier": "standard"}), owner.id, miniapp=False
        ),
        409,
    )
    async with sessions() as db, db.begin():
        price = await db.get(Tariff, 6)
        assert price is not None
        price.enabled = False
        price.amount_minor += 100
        price.revision += 1
    paid = await reconcile(order.id, owner.id, simulated="succeeded")
    assert paid.amount_minor == amount
    async with sessions() as db, db.begin():
        invitation = await db.get(Invitation, row.id, with_for_update=True)
        assert invitation is not None and invitation.expires_at == paid.updated_at + timedelta(
            days=90
        )
        assert (await payment_summaries(db, [row.id]))[row.id][0] == 3
        await consume_credit(db, invitation)
        await db.flush()
        assert (await payment_summaries(db, [row.id]))[row.id][0] == 2
        revision = invitation.revision
    addon = await checkout(
        Checkout(
            invitation_id=row.id,
            revision=revision,
            tariff_revision=renewal_revision,
            product="extend30",
        ),
        owner.id,
        miniapp=False,
    )
    assert (await reconcile(addon.id, owner.id, simulated="succeeded")).status == "succeeded"
    async with sessions() as db, db.begin():
        grant, invitation = await locked_order(db, addon.id)
        await record_refund(db, grant, invitation, grant.amount_minor, "mock")
    async with sessions() as db:
        invitation = await db.get(Invitation, row.id)
        assert invitation is not None and invitation.expires_at == paid.updated_at + timedelta(
            days=90
        )
        assert (await payment_summaries(db, [row.id]))[row.id][0] == 2
    async with sessions() as db, db.begin():
        grant, invitation = await locked_order(db, order.id)
        await record_refund(db, grant, invitation, grant.amount_minor, "mock")
    async with sessions() as db:
        invitation = await db.get(Invitation, row.id)
        assert invitation is not None and invitation.status == "revoked"
        assert (await payment_summaries(db, [row.id]))[row.id][0] == 0
    await engine.dispose()
    print(
        "R5_PREMIUM_PASS: disabled tariff, price snapshot, retry, tier conflict, 90 days, 3 credits, renewal refund, publication refund"
    )


if __name__ == "__main__":
    asyncio.run(main())
