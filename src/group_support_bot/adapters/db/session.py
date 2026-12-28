"""The async database engine and a reachability check."""

from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


def create_engine(
    database_url: str, pool_size: int, timeout_seconds: float | None = None
) -> AsyncEngine:
    """The engine; with a time limit, connecting, each statement and each wait for a free
    connection may take that long. Migrations give none: building an index may take longer.

    The driver needs its own limits: a timeout around a write cancels it, but the rollback after
    it still waits on a database that stopped answering.
    """
    limits: dict[str, Any] = {}
    if timeout_seconds is not None:
        limits = {
            "pool_timeout": timeout_seconds,
            "connect_args": {"timeout": timeout_seconds, "command_timeout": timeout_seconds},
        }
    return create_async_engine(database_url, pool_size=pool_size, pool_pre_ping=True, **limits)


async def is_database_reachable(engine: AsyncEngine) -> bool:
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError, OSError:
        return False
    return True
