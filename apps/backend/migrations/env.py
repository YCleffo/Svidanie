import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from app.config import settings
from app.db import Base, engine


def run_migrations_offline() -> None:
    context.configure(url=settings.database_url.render_as_string(hide_password=False),
                      target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    def migrate(connection: Connection) -> None:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()

    async with engine.connect() as connection:
        await connection.run_sync(migrate)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
