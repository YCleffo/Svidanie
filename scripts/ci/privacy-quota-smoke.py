"""Exercise database quotas with disposable synthetic service-level fixtures."""

import asyncio
import base64
from collections import Counter
from collections.abc import Awaitable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, Request
from sqlalchemy import delete, func, select

from app.auth.router import sessions
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate
from app.invitations.models import Invitation
from app.invitations.router import create
from app.media.models import MediaAsset
from app.media.router import QUOTA, upload

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII="
)


async def fixture():
    key = uuid4()
    async with sessions() as db, db.begin():
        db.add(Creator(id=key, telegram_id=int(key.hex[:13], 16), display_name="Quota fixture"))
    return CreatorView(id=key, display_name="Quota fixture", username=None)


async def outcome(operation: Awaitable[object]) -> int:
    try:
        await operation
        return 201
    except HTTPException as exc:
        return exc.status_code


def image_request():
    async def receive():
        return {"type": "http.request", "body": PNG, "more_body": False}

    return Request(
        {"type": "http", "headers": [(b"content-type", b"application/octet-stream")]}, receive
    )


async def count(model: type[Invitation] | type[MediaAsset], owner: CreatorView) -> int | None:
    async with sessions() as db:
        return await db.scalar(
            select(func.count()).select_from(model).where(model.creator_id == owner.id)
        )


async def main():
    if (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) != (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    ):
        raise SystemExit("Isolated synthetic stack required")
    async with sessions() as db:
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
    draft = InvitationCreate.model_validate(
        {
            "template_id": "meeting",
            "template_version": template.published_version,
            "content": {"recipient": "Quota fixture", "message": "Synthetic", "theme": "rose"},
        }
    )
    owner = await fixture()
    for _ in range(12):
        assert await asyncio.gather(*(outcome(create(draft, owner)) for _ in range(8))) == [201] * 8
    results = Counter(await asyncio.gather(*(outcome(create(draft, owner)) for _ in range(8))))
    assert results == {201: 4, 409: 4}, results
    assert await count(Invitation, owner) == 100
    print("INVITATION_QUOTA_PASS", dict(results), flush=True)

    for _ in range(19):
        assert await outcome(upload("image", image_request(), owner)) == 201
    results = Counter(
        await asyncio.gather(*(outcome(upload("image", image_request(), owner)) for _ in range(4)))
    )
    assert results[201] == 1 and set(results) <= {201, 409, 429}, results
    assert await count(MediaAsset, owner) == 20
    assert await outcome(upload("image", image_request(), owner)) == 409
    print("MEDIA_COUNT_QUOTA_PASS", dict(results), flush=True)

    byte_owner = await fixture()
    now = datetime.now(UTC)
    synthetic_id = uuid4()
    try:
        async with sessions() as db, db.begin():
            db.add(
                MediaAsset(
                    id=synthetic_id,
                    creator_id=byte_owner.id,
                    kind="image",
                    mime="image/webp",
                    size=QUOTA - 1,
                    created_at=now,
                    expires_at=now + timedelta(hours=1),
                )
            )
        assert await outcome(upload("image", image_request(), byte_owner)) == 409
        assert await count(MediaAsset, byte_owner) == 1
        print("MEDIA_BYTE_QUOTA_PASS", flush=True)
    finally:
        # The artificial quota row has no physical media and must never enter a backup.
        async with sessions() as db, db.begin():
            await db.execute(delete(MediaAsset).where(MediaAsset.id == synthetic_id))
        await engine.dispose()
    assert await count(MediaAsset, byte_owner) == 0
    await engine.dispose()
    print("MEDIA_QUOTA_FIXTURE_CLEANUP_PASS", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
