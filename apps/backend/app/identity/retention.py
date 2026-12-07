import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import delete

from app.auth.models import AdminTelegramChallenge, Session
from app.auth.router import sessions
from app.core.worker_health import pulse
from app.identity.models import CreatorSession, InitReplay, LoginChallenge

logger = logging.getLogger(__name__)


async def cleanup_identity() -> None:
    now = datetime.now(UTC)
    async with sessions() as db, db.begin():
        await db.execute(delete(Session).where(Session.expires_at <= now))
        await db.execute(
            delete(AdminTelegramChallenge).where(AdminTelegramChallenge.expires_at <= now)
        )
        await db.execute(delete(CreatorSession).where(CreatorSession.expires_at <= now))
        await db.execute(delete(LoginChallenge).where(LoginChallenge.expires_at <= now))
        await db.execute(delete(InitReplay).where(InitReplay.expires_at <= now))


async def retention_loop() -> None:
    while True:
        try:
            await cleanup_identity()
            pulse("retention")
        except Exception:
            logger.warning("Identity retention temporarily unavailable")
        await asyncio.sleep(600)
