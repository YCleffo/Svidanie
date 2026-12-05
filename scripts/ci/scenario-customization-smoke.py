"""Exercise custom scenarios, stage media and paid edits on an isolated mock stack."""

import asyncio
import base64
from collections.abc import Awaitable, Mapping
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from sqlalchemy import select

from app.auth.router import sessions
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import (
    InvitationCreate,
    InvitationUpdate,
    MeetingLocation,
    RecipientReply,
)
from app.invitations.models import Invitation
from app.invitations.router import (
    create,
    creation_result,
    listing,
    public_media,
    recipient,
    reply,
    update,
)
from app.media.router import upload
from app.payments.contracts import Checkout
from app.payments.router import checkout, config
from app.payments.service import reconcile

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII="
)


def image_request():
    async def receive():
        return {"type": "http.request", "body": PNG, "more_body": False}

    return Request(
        {"type": "http", "headers": [(b"content-type", b"application/octet-stream")]}, receive
    )


async def fixture():
    key = uuid4()
    async with sessions() as db, db.begin():
        db.add(Creator(id=key, telegram_id=int(key.hex[:13], 16), display_name="Scenario fixture"))
    return CreatorView(id=key, display_name="Scenario fixture", username=None)


async def outcome(coro: Awaitable[object]) -> int:
    try:
        await coro
        return 200
    except HTTPException as exc:
        return exc.status_code


async def main():
    if (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) != (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    ):
        raise SystemExit("Isolated synthetic stack required")
    owner, other = await fixture(), await fixture()
    upload_key = uuid4()
    photo = await upload("image", image_request(), owner, upload_key)
    repeated_photo = await upload("image", image_request(), owner, upload_key)
    assert repeated_photo.id == photo.id
    other_photo = await upload("image", image_request(), other)
    custom = {
        "titles": {"opening": "Welcome", "message": "Personal headline", "decision": "Meet?"},
        "buttons": {"open": "Start", "decline": "Not today"},
        "options": {"food": ["Pizza", "Sushi"], "place": ["Park"]},
        "photos": {"opening": str(photo.id)},
    }
    content = {
        "recipient": "Scenario fixture",
        "message": "Original",
        "theme": "rose",
        "scenario": custom,
    }

    async with sessions() as db:
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
    version = template.published_version

    def body(value: Mapping[str, object], media: list[UUID]) -> InvitationCreate:
        return InvitationCreate.model_validate(
            {
                "template_id": "meeting",
                "template_version": version,
                "content": value,
                "media_ids": media,
            }
        )

    assert await outcome(create(body(content, []), owner)) == 422
    assert (
        await outcome(
            create(
                body(
                    {**content, "scenario": {**custom, "photos": {"opening": str(other_photo.id)}}},
                    [other_photo.id],
                ),
                owner,
            )
        )
        == 404
    )
    creation_key = uuid4()
    draft, duplicate = await asyncio.gather(
        create(body(content, [photo.id]), owner, creation_key),
        create(body(content, [photo.id]), owner, creation_key),
    )
    assert duplicate.id == draft.id
    assert (await creation_result(creation_key, owner)).id == draft.id
    assert await outcome(creation_result(creation_key, other)) == 404
    assert len(await listing(owner)) == 1
    assert draft.content.scenario.photos["opening"] == photo.id

    async def read():
        return next(item for item in await listing(owner) if item.id == draft.id)

    # Omitted custom settings in old client preserve persisted customization.
    row = await update(
        draft.id,
        InvitationUpdate.model_validate(
            {
                "revision": draft.revision,
                "content": {"recipient": "Legacy client", "message": "Edited", "theme": "rose"},
            }
        ),
        owner,
    )
    assert row.content.scenario.photos["opening"] == photo.id
    prices = await config()
    order = await checkout(
        Checkout(
            invitation_id=row.id, revision=row.revision, tariff_revision=prices.tariff.revision
        ),
        owner,
    )
    await reconcile(order.id, owner.id, simulated="succeeded")
    row = await read()
    assert row.token
    token = row.token
    request = Request({"type": "http", "headers": []})
    public = await recipient(token, request)
    assert (
        public.title == "Personal headline" and public.content.scenario.buttons["open"] == "Start"
    )
    assert (await public_media(token, request, photo.id)).media_type.startswith("image/")
    assert await outcome(public_media(token, request, other_photo.id)) == 404
    assert (
        await outcome(
            reply(
                token,
                RecipientReply(
                    decision="accepted",
                    answers={
                        "date": "2030-12-01",
                        "time": "18:30",
                        "place": "Park",
                        "food": "Tampered",
                    },
                ),
                request,
            )
        )
        == 422
    )
    position = MeetingLocation(
        latitude=55.75, longitude=37.61, address="Example address", source="geoapify"
    )
    answer = RecipientReply(
        decision="accepted",
        answers={"date": "2030-12-01", "time": "18:30", "food": "Sushi", "place": "Our place"},
        location=position,
    )
    await reply(token, answer, request)
    await reply(token, answer, request)
    assert await outcome(reply(token, answer.model_copy(update={"location": None}), request)) == 409
    row = await read()
    assert row.response == answer
    tariff = next(item for item in prices.addons if item.product == "edit")
    purchase = await checkout(
        Checkout(
            invitation_id=row.id,
            revision=row.revision,
            tariff_revision=tariff.revision,
            product="edit",
        ),
        owner,
    )
    await reconcile(purchase.id, owner.id, simulated="succeeded")
    row = await read()
    assert row.edit_credits == 1
    invalid = InvitationUpdate.model_validate(
        {"revision": row.revision, "content": content, "media_ids": []}
    )
    assert await outcome(update(row.id, invalid, owner)) == 422
    assert (await read()).edit_credits == 1
    revised = InvitationUpdate.model_validate(
        {
            "revision": row.revision,
            "content": {**content, "scenario": {**custom, "photos": {"decision": str(photo.id)}}},
            "media_ids": [photo.id],
        }
    )
    saved = await update(row.id, revised, owner)
    assert saved.edit_credits == 0 and saved.token == token
    assert saved.response == answer
    assert saved.content.scenario.photos == {"decision": photo.id}
    async with sessions() as db, db.begin():
        invitation = await db.scalar(
            select(Invitation).where(Invitation.id == row.id).with_for_update()
        )
        assert invitation is not None
        invitation.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    assert await outcome(public_media(token, request, photo.id)) == 410
    await engine.dispose()
    print(
        "SCENARIO_CUSTOMIZATION_PASS: legacy, ownership, stage photos, optional choices, paid edit rollback, response, expiry"
    )


if __name__ == "__main__":
    asyncio.run(main())
