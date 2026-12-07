"""Enable only untouched draft tariffs on the isolated Stars test network."""

import asyncio

from sqlalchemy import update

from app.auth.router import sessions
from app.config import settings
from app.core.telegram_test import manual_test_environment
from app.db import engine
from app.payments.stars_models import StarsTariff


async def main() -> None:
    if not settings.telegram_api_test or not manual_test_environment(settings):
        raise RuntimeError("Isolated Stars test network required")
    try:
        async with sessions() as db, db.begin():
            await db.execute(
                update(StarsTariff)
                .where(StarsTariff.enabled.is_(False), StarsTariff.revision == 2)
                .values(enabled=True, revision=3)
            )
    finally:
        await engine.dispose()
    print("STARS_TEST_TARIFFS_READY")


if __name__ == "__main__":
    asyncio.run(main())
