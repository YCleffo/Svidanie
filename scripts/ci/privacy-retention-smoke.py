"""Retention smoke: run inside the backend of an isolated synthetic Compose stack."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import delete

from app.auth.models import Account, Session
from app.auth.router import sessions
from app.config import settings
from app.db import engine
from app.identity.models import Creator, CreatorSession, InitReplay, LoginChallenge
from app.identity.retention import cleanup_identity


async def main():
    if (
        settings.payment_mode != "mock"
        or settings.payment_test_guard != "isolated-ci-only"
        or settings.telegram_bot_token != "synthetic-test-token"
    ):
        raise SystemExit("Isolated synthetic stack required")
    now = datetime.now(UTC)
    admin_id, creator_id = uuid4(), uuid4()
    keys = [uuid4().hex + uuid4().hex for _ in range(10)]
    models = (Session, CreatorSession, LoginChallenge, InitReplay)
    pairs = [(model, keys[i * 2], keys[i * 2 + 1]) for i, model in enumerate(models)]
    try:
        async with sessions() as db, db.begin():
            db.add(
                Account(
                    id=admin_id,
                    login=f"retention-{admin_id.hex}",
                    password_hash="disabled-fixture",
                    active=False,
                )
            )
            db.add(
                Creator(
                    id=creator_id,
                    telegram_id=int(creator_id.hex[:15], 16),
                    display_name="Retention fixture",
                )
            )
            await db.flush()
            for i, expires in enumerate((now - timedelta(minutes=1), now + timedelta(hours=1))):
                db.add_all(
                    [
                        Session(token_hash=keys[i], account_id=admin_id, expires_at=expires),
                        CreatorSession(
                            token_hash=keys[2 + i], creator_id=creator_id, expires_at=expires
                        ),
                        LoginChallenge(
                            code_hash=keys[4 + i],
                            browser_hash=keys[8 + i],
                            creator_id=creator_id,
                            expires_at=expires,
                        ),
                        InitReplay(digest=keys[6 + i], expires_at=expires),
                    ]
                )
        await cleanup_identity()
        async with sessions() as db:
            for model, expired, active in pairs:
                assert await db.get(model, expired) is None, model.__name__
                assert await db.get(model, active) is not None, model.__name__
        print("PRIVACY_RETENTION_SMOKE_PASS: 4 expired records removed, 4 active records retained")
    finally:
        async with sessions() as db, db.begin():
            await db.execute(delete(Account).where(Account.id == admin_id))
            await db.execute(delete(Creator).where(Creator.id == creator_id))
            await db.execute(delete(InitReplay).where(InitReplay.digest.in_(keys[6:8])))
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
