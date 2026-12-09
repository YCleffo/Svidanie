"""Bound query count and concurrent read latency on the disposable synthetic database."""

import asyncio
import base64
import math
import statistics
from datetime import UTC, datetime, timedelta
from time import perf_counter
from uuid import UUID, uuid4

from fastapi import Request
from sqlalchemy import event, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import sessions
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.attachments import views
from app.invitations.contracts import InvitationCreate
from app.invitations.models import Invitation, InvitationAttachment
from app.invitations.router import build_view, create, listing
from app.media.router import upload
from app.payments.addons import eligible_credit, pending
from app.payments.models import PaymentOrder

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII="
)


def image_request() -> Request:
    async def receive():
        return {"type": "http.request", "body": PNG, "more_body": False}

    return Request(
        {"type": "http", "headers": [(b"content-type", b"application/octet-stream")]}, receive
    )


async def baseline_credits(db: AsyncSession, invitation_id: UUID) -> int:
    # Keep the former per-invitation query as a reference for the batched listing.
    return int(
        await db.scalar(
            select(
                func.coalesce(func.sum(PaymentOrder.edit_credits - PaymentOrder.credits_used), 0)
            ).where(*eligible_credit(invitation_id))
        )
        or 0
    )


async def main() -> None:
    assert (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) == (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    ), "Disposable synthetic database required"
    owner_id, stranger_id = uuid4(), uuid4()
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        for id in (owner_id, stranger_id):
            db.add(Creator(id=id, telegram_id=int(id.hex[:13], 16), display_name="R7 fixture"))
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
        version = template.published_version
    owner = CreatorView(id=owner_id, display_name="R7 fixture", username=None)
    outsider = CreatorView(id=stranger_id, display_name="R7 fixture", username=None)
    draft = await create(
        InvitationCreate.model_validate(
            {
                "template_id": "meeting",
                "template_version": version,
                "content": {"recipient": "Fixture", "message": "R7", "theme": "rose"},
            }
        ),
        owner,
    )
    # Real normalized media keeps the fixture consistent with the backup contract.
    assets = [(await upload("image", image_request(), owner)).id for _ in range(2)]
    ids = [draft.id] + [uuid4() for _ in range(99)]
    async with sessions() as db, db.begin():
        original = await db.get(Invitation, draft.id)
        assert original is not None
        for index, id in enumerate(ids[1:], 1):
            db.add(
                Invitation(
                    id=id,
                    creator_id=owner_id,
                    template_id=original.template_id,
                    template_version=original.template_version,
                    snapshot=original.snapshot,
                    content=original.content,
                    status="published" if index % 2 else "draft",
                    revision=1,
                    created_at=now,
                    expires_at=now + timedelta(days=30) if index % 2 else None,
                    notify_attempts=0,
                )
            )
        db.add(
            Invitation(
                id=uuid4(),
                creator_id=stranger_id,
                template_id=original.template_id,
                template_version=original.template_version,
                snapshot=original.snapshot,
                content=original.content,
                status="draft",
                revision=1,
                created_at=now,
                notify_attempts=0,
            )
        )
        await db.flush()
        for position, asset in enumerate(reversed(assets)):
            db.add(InvitationAttachment(invitation_id=ids[1], media_id=asset, position=position))
        for status, used, revoked in [
            ("succeeded", 0, False),
            ("succeeded", 1, False),
            ("succeeded", 0, True),
            ("pending", 0, False),
        ]:
            db.add(
                PaymentOrder(
                    id=uuid4(),
                    invitation_id=ids[1],
                    creator_id=owner_id,
                    product="edit",
                    extension_days=0,
                    edit_credits=1,
                    credits_used=used,
                    benefits_revoked=revoked,
                    invitation_revision=1,
                    amount_minor=9900,
                    label="Fixture",
                    mode="mock",
                    shop_id="mock",
                    return_url="https://example.invalid",
                    status=status,
                    created_at=now,
                    updated_at=now,
                )
            )
    count = 0

    def count_queries(*_: object) -> None:
        nonlocal count
        count += 1

    event.listen(engine.sync_engine, "before_cursor_execute", count_queries)
    try:
        t0 = perf_counter()
        optimized = await listing(owner)
        optimized_ms = (perf_counter() - t0) * 1000
        optimized_count = count
        assert len(optimized) == 100 and optimized_count <= 3, optimized_count
        by_id = {row.id: row for row in optimized}
        assert set(by_id) == set(ids)
        assert [asset.id for asset in by_id[ids[1]].attachments] == list(reversed(assets))
        assert by_id[ids[1]].edit_credits == 1 and by_id[ids[1]].pending_payment
        assert len(await listing(outsider)) == 1
        count = 0
        t0 = perf_counter()
        async with sessions() as db:
            source = list(
                await db.scalars(
                    select(Invitation)
                    .where(Invitation.creator_id == owner_id)
                    .order_by(Invitation.created_at.desc(), Invitation.id.desc())
                    .limit(100)
                )
            )
            baseline = [
                build_view(
                    row,
                    await views(db, row),
                    (
                        await baseline_credits(db, row.id) if row.status == "published" else 0,
                        await pending(db, row.id) is not None,
                    ),
                )
                for row in source
            ]
        baseline_ms = (perf_counter() - t0) * 1000
        baseline_count = count
        assert baseline == optimized
        assert baseline_count >= 200
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", count_queries)
    print(
        f"R7_QUERY_PASS rows=100 baseline_queries={baseline_count} optimized_queries={optimized_count} "
        f"baseline_ms={baseline_ms:.1f} optimized_ms={optimized_ms:.1f}",
        flush=True,
    )

    semaphore = asyncio.Semaphore(8)

    async def read() -> float:
        async with semaphore:
            start = perf_counter()
            result = await listing(owner)
            assert result == optimized
            return (perf_counter() - start) * 1000

    start = perf_counter()
    timings = await asyncio.gather(*(read() for _ in range(80)))
    p95 = sorted(timings)[math.ceil(len(timings) * 0.95) - 1]
    print(
        f"R7_READ_LOAD_PASS requests=80 concurrency=8 errors=0 "
        f"p50_ms={statistics.median(timings):.1f} p95_ms={p95:.1f} "
        f"rps={len(timings) / (perf_counter() - start):.1f}",
        flush=True,
    )
    async with sessions() as db:
        indexes = set(
            await db.scalars(text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"))
        )
        assert {
            "ix_invitations_creator_created_id",
            "ix_invitations_created_id",
            "ix_creator_sessions_creator_expiry",
            "ix_payment_orders_mode_updated_id",
            "ix_payment_orders_mode_created_id",
            "ix_support_tickets_creator_updated_id",
            "ix_support_tickets_updated_id",
            "ix_support_messages_ticket_created_id",
        } <= indexes
    await engine.dispose()
    print("R7_INDEXES_PASS", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
