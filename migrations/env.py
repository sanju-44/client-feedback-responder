"""Alembic environment: runs migrations with the async engine from settings."""

import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from group_support_bot.adapters.db.models import Base
from group_support_bot.adapters.db.session import create_engine

# The API's own start-up check: a bad setting is logged by name only, never with its value.
from group_support_bot.app.main import load_settings_or_exit

target_metadata = Base.metadata


def _run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    settings = load_settings_or_exit()
    engine = create_engine(settings.database_url, settings.database_pool_size)
    async with engine.connect() as connection:
        await connection.run_sync(_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(url=load_settings_or_exit().database_url, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(_run_online())
