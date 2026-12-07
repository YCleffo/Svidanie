"""Create a disposable invitation with real normalized media for backup verification."""

import asyncio
import base64
import os
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi import Request

from app.auth.router import sessions
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate
from app.invitations.router import create
from app.media.router import upload
from app.payments.credentials import MerchantCredential

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII="
)


async def main():
    ci = (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) == (
        "mock",
        "isolated-ci-only",
        "synthetic-test-token",
    )
    local_tls = (
        settings.deployment_mode == "production"
        and settings.auth_origins == "https://localhost:8443"
        and settings.payment_mode == "disabled"
        and not settings.telegram_auth_enabled
    )
    if os.environ.get("BACKUP_DRILL_FIXTURE") != "1" or not (ci or local_tls):
        raise SystemExit("Disposable test stack required")
    owner = uuid4()
    async with sessions() as db, db.begin():
        db.add(
            Creator(id=owner, telegram_id=int(owner.hex[:13], 16), display_name="Backup fixture")
        )
    creator = CreatorView(id=owner, display_name="Backup fixture", username=None)
    async with sessions() as db, db.begin():
        if await db.get(MerchantCredential, "yookassa_test") is None:
            encrypted = Fernet(Fernet.generate_key()).encrypt(
                b"yookassa_test:12345:test_backup_fixture"
            )
            db.add(
                MerchantCredential(
                    mode="yookassa_test",
                    shop_id="12345",
                    ciphertext=encrypted.decode("ascii"),
                    revision=1,
                )
            )

    async def receive():
        return {"type": "http.request", "body": PNG, "more_body": False}

    req = Request(
        {"type": "http", "headers": [(b"content-type", b"application/octet-stream")]}, receive
    )
    asset = await upload("image", req, creator)
    async with sessions() as db:
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
    version = template.published_version

    draft = await create(
        InvitationCreate.model_validate(
            {
                "template_id": "meeting",
                "template_version": version,
                "content": {
                    "recipient": "Backup fixture",
                    "message": "Synthetic recovery data",
                    "theme": "rose",
                },
                "media_ids": [str(asset.id)],
            }
        ),
        creator,
    )
    print("BACKUP_FIXTURE_PASS", draft.id, asset.id)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
