from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import sessions
from app.auth.security import token_digest
from app.config import settings
from app.core.telegram_test import creator_allowed
from app.identity.models import Creator, LoginChallenge
from app.identity.security import TelegramIdentity


async def upsert_creator(db: AsyncSession, identity: TelegramIdentity) -> UUID:
    stmt = insert(Creator).values(
        id=uuid4(),
        telegram_id=identity.id,
        display_name=identity.first_name,
        username=identity.username,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[Creator.telegram_id],
        set_={"display_name": identity.first_name, "username": identity.username},
    ).returning(Creator.id)
    result = await db.scalar(stmt)
    if result is None:
        raise RuntimeError("Creator upsert failed")
    return result


async def cancel(code: str) -> None:
    async with sessions() as db, db.begin():
        row = await db.scalar(
            select(LoginChallenge)
            .where(LoginChallenge.code_hash == token_digest(code))
            .with_for_update()
        )
        if row is not None and row.creator_id is None:
            await db.delete(row)


async def approve(code: str, identity: TelegramIdentity) -> bool:
    if not creator_allowed(settings, identity.id):
        return False
    async with sessions() as db, db.begin():
        row = await db.scalar(
            select(LoginChallenge)
            .where(LoginChallenge.code_hash == token_digest(code))
            .with_for_update()
        )
        if row is None or row.expires_at <= datetime.now(UTC) or row.creator_id is not None:
            return False
        row.creator_id = await upsert_creator(db, identity)
        return True
