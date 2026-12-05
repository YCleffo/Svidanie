"""Service-level entitlement regression on the disposable mock database only."""

import asyncio
from collections.abc import Awaitable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from app.auth.router import sessions
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate, InvitationUpdate, InvitationView
from app.invitations.models import Invitation
from app.invitations.router import create, listing, update
from app.payments.contracts import Checkout, OrderView, Product
from app.payments.ledger import record_refund
from app.payments.models import FinanceEvent, PaymentOrder
from app.payments.router import checkout, config
from app.payments.service import reconcile


async def main():
    if (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) != (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    ):
        raise SystemExit("Isolated synthetic stack required")
    owner_id = uuid4()
    async with sessions() as db, db.begin():
        db.add(
            Creator(
                id=owner_id, telegram_id=int(owner_id.hex[:13], 16), display_name="Addon fixture"
            )
        )
    owner = CreatorView(id=owner_id, display_name="Addon fixture", username=None)
    prices = await config()
    tariffs = {a.product: a for a in prices.addons}
    assert set(tariffs) == {"edit", "extend30", "extend90", "extend365"}
    content = {"recipient": "Fixture", "message": "Original", "theme": "rose"}
    async with sessions() as db:
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
    version = template.published_version

    draft = await create(
        InvitationCreate.model_validate(
            {"template_id": "meeting", "template_version": version, "content": content}
        ),
        owner,
    )

    async def read():
        return next(r for r in await listing(owner) if r.id == draft.id)

    async def buy(row: InvitationView, product: Product) -> OrderView:
        tariff = prices.tariff if product == "publication" else tariffs[product]
        return await checkout(
            Checkout(
                invitation_id=row.id,
                revision=row.revision,
                tariff_revision=tariff.revision,
                product=product,
            ),
            owner,
        )

    async def save(row: InvitationView, message: str) -> InvitationView:
        return await update(
            row.id,
            InvitationUpdate.model_validate(
                {"revision": row.revision, "content": {**content, "message": message}}
            ),
            owner,
        )

    async def outcome(coro: Awaitable[object]) -> int:
        try:
            await coro
            return 200
        except HTTPException as exc:
            return exc.status_code

    async def settle(order: OrderView, result: str = "succeeded") -> OrderView:
        return await reconcile(order.id, owner.id, simulated=result)

    async def refund(order: OrderView) -> None:
        async with sessions() as db, db.begin():
            invitation = await db.scalar(
                select(Invitation).where(Invitation.id == draft.id).with_for_update()
            )
            row = await db.scalar(
                select(PaymentOrder).where(PaymentOrder.id == order.id).with_for_update()
            )
            assert row is not None
            await record_refund(db, row, invitation, row.amount_minor, "mock")

    assert await outcome(buy(draft, "edit")) == 409
    publication = await buy(draft, "publication")
    await settle(publication)
    row = await read()
    token, expiry = row.token, row.expires_at
    assert row.edit_credits == 0 and expiry is not None
    assert await outcome(save(row, "Unpaid")) == 409
    old = row
    first, second = await asyncio.gather(buy(row, "edit"), buy(row, "edit"))
    assert first.id == second.id
    assert await outcome(buy(row, "extend30")) == 409
    assert await outcome(save(row, "Pending")) == 409
    await asyncio.gather(settle(first), settle(first))
    assert (await buy(old, "edit")).id == first.id
    row = await read()
    assert row.edit_credits == 1
    invalid_attachment = InvitationUpdate.model_validate(
        {
            "revision": row.revision,
            "content": content,
            "media_ids": [str(uuid4())],
        }
    )
    assert await outcome(update(row.id, invalid_attachment, owner)) == 404
    assert (await read()).edit_credits == 1
    async with sessions() as db, db.begin():
        invitation = await db.get(Invitation, draft.id)
        assert invitation is not None
        invitation.response = {"decision": "accepted", "answers": {"place": "Park"}}
        invitation.responded_at = datetime.now(UTC)
    assert sorted(
        await asyncio.gather(outcome(save(row, "Paid A")), outcome(save(row, "Paid B")))
    ) == [200, 409]
    row = await read()
    assert row.edit_credits == 0 and row.token == token and row.expires_at == expiry
    assert await outcome(save(row, "Unpaid again")) == 409
    await refund(first)
    assert (await read()).status == "published"
    row = await read()
    renewal = await buy(row, "extend90")
    await settle(renewal)
    row = await read()
    assert row.expires_at == expiry + timedelta(days=90) and row.edit_credits == 2
    assert row.response is not None and row.response.answers["place"] == "Park"
    await save(row, "Paid bundle edit")
    await refund(renewal)
    await refund(renewal)
    row = await read()
    assert row.expires_at == expiry and row.edit_credits == 0 and row.token == token
    canceled = await buy(row, "extend30")
    await settle(canceled, "canceled")
    assert (await read()).expires_at == expiry
    # Simulate expiry without waiting 30 days: modify only this disposable fixture.
    async with sessions() as db, db.begin():
        invitation = await db.get(Invitation, draft.id)
        assert invitation is not None
        expired_at = datetime.now(UTC) - timedelta(days=1)
        invitation.expires_at = expired_at
        base = await db.get(PaymentOrder, publication.id)
        assert base is not None
        base.updated_at = expired_at - timedelta(days=30)
    row = await read()
    assert await outcome(buy(row, "edit")) == 409
    before = datetime.now(UTC)
    renewed = await buy(row, "extend30")
    await settle(renewed)
    row = await read()
    assert row.expires_at is not None and before + timedelta(
        days=30
    ) <= row.expires_at <= datetime.now(UTC) + timedelta(days=30)
    assert row.edit_credits == 1 and row.token == token
    annual = await buy(row, "extend365")
    await settle(annual)
    after = await read()
    assert row.expires_at is not None
    assert after.expires_at == row.expires_at + timedelta(days=365) and after.edit_credits == 5
    await refund(renewed)
    after = await read()
    assert after.edit_credits == 4 and after.status == "published"
    assert after.expires_at is not None and after.expires_at >= before + timedelta(days=365)
    await refund(publication)
    after = await read()
    assert after.status == "revoked" and after.edit_credits == 0
    assert await outcome(buy(after, "extend30")) == 409
    async with sessions() as db:
        assert (
            await db.scalar(
                select(func.count())
                .select_from(FinanceEvent)
                .where(FinanceEvent.order_id == first.id, FinanceEvent.kind == "capture")
            )
            == 1
        )
    await engine.dispose()
    print(
        "PAID_ADDONS_SMOKE_PASS: concurrent checkout and edit, duplicate capture, cancellation, expiry renewal, stacked grants, refunds"
    )


if __name__ == "__main__":
    asyncio.run(main())
