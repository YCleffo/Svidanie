import asyncio
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from anyio import to_thread
from sqlalchemy import select

from app.auth.router import sessions
from app.config import settings
from app.core.worker_health import pulse
from app.invitations.attachments import referenced
from app.media.models import MediaAsset

logger = logging.getLogger(__name__)


async def cleanup() -> None:
    root = Path(settings.media_root)
    now = datetime.now(UTC)
    removed: list[UUID] = []
    async with sessions() as db, db.begin():
        expired = await db.scalars(
            select(MediaAsset)
            .where(
                MediaAsset.expires_at <= now,
                ~referenced(),
            )
            .limit(100)
            .with_for_update(skip_locked=True)
        )
        ids = [row.id for row in expired]
        for asset_id in ids:
            row = await db.get(MediaAsset, asset_id)
            if row is not None and not await db.scalar(select(referenced(asset_id))):
                await db.delete(row)
                removed.append(asset_id)
    for asset_id in removed:
        (root / asset_id.hex).unlink(missing_ok=True)
    # Reconcile files left by interrupted writes/deletes after a grace period.
    for file in await to_thread.run_sync(lambda: list(root.iterdir())):
        try:
            asset_id = UUID(hex=file.name)
        except ValueError:
            continue
        if (
            file.name != asset_id.hex
            or not file.is_file()
            or file.stat().st_mtime > (now - timedelta(hours=1)).timestamp()
        ):
            continue
        async with sessions() as db:
            if await db.get(MediaAsset, asset_id) is None:
                file.unlink(missing_ok=True)


async def cleanup_loop() -> None:
    while True:
        try:
            await cleanup()
            pulse("media")
        except Exception:
            logger.exception("Media cleanup failed")
        await asyncio.sleep(600)
