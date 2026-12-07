"""Copy regression on an isolated synthetic database."""

import asyncio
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
from app.invitations.contracts import InvitationCreate
from app.invitations.models import Invitation
from app.invitations.router import create, duplicate
from app.payments.models import PaymentOrder


async def main() -> None:
    assert settings.payment_mode == "mock" and settings.payment_test_guard == "isolated-ci-only"
    assert settings.deployment_mode == "local"
    owner_id, other_id = uuid4(), uuid4()
    async with sessions() as db, db.begin():
        for ident in (owner_id, other_id):
            db.add(
                Creator(id=ident, telegram_id=int(ident.hex[:13], 16), display_name="Copy fixture")
            )
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
        version = template.published_version
    owner = CreatorView(id=owner_id, display_name="Copy fixture", username=None)
    other = CreatorView(id=other_id, display_name="Other fixture", username=None)
    original = await create(
        InvitationCreate.model_validate(
            {
                "template_id": "meeting",
                "template_version": version,
                "content": {
                    "recipient": "Fixture",
                    "message": "Copy this",
                    "theme": "rose",
                    "scenario": {
                        "opening": {"mode": "scheduled"},
                        "pages": [
                            {"title": "First", "message": "Page one"},
                            {"title": "Second", "message": "Page two"},
                        ],
                    },
                },
                "opens_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            }
        ),
        owner,
    )
    key = uuid4()
    try:
        await duplicate(original.id, other, key)
    except HTTPException as exc:
        assert exc.status_code == 404
    else:
        raise AssertionError("Owner isolation failed")
    first, second = await asyncio.gather(
        duplicate(original.id, owner, key), duplicate(original.id, owner, key)
    )
    assert first == second and first.id != original.id
    assert first.status == "draft" and first.revision == 1
    assert first.content.message == original.content.message
    assert first.content.scenario.pages == original.content.scenario.pages
    assert [page.title for page in first.content.scenario.pages] == ["First", "Second"]
    assert first.snapshot == original.snapshot and first.attachments == original.attachments
    assert (
        first.content.scenario.opening is not None and first.content.scenario.opening.mode == "none"
    )
    assert not first.opens_at and not first.pin_enabled and not first.token
    assert not first.response and not first.expires_at and not first.pending_payment
    assert first.edit_credits == 0
    assert (await duplicate(original.id, owner, uuid4())).id != first.id
    async with sessions() as db:
        source = await db.get(Invitation, original.id)
        assert source is not None and source.opens_at is not None
        assert (
            await db.scalar(
                select(func.count())
                .select_from(PaymentOrder)
                .where(PaymentOrder.creator_id == owner_id)
            )
            == 0
        )
        assert (
            await db.scalar(
                select(func.count())
                .select_from(Invitation)
                .where(Invitation.creator_id == owner_id)
            )
            == 3
        )
    await engine.dispose()
    print("R1_COPY_PASS: owner isolation, parallel retry, independent copy, reset opening")


if __name__ == "__main__":
    asyncio.run(main())
