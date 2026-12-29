"""The MCP server's connections to Postgres."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


def create_engine(database_url: str, timeout_seconds: float | None = None) -> AsyncEngine:
    """The engine; with a time limit, every wait for the database may take that long. Writing the
    index gives none: a large program takes longer.
    """
    limits: dict[str, Any] = {}
    if timeout_seconds is not None:
        limits = {
            "pool_timeout": timeout_seconds,
            "connect_args": {"timeout": timeout_seconds, "command_timeout": timeout_seconds},
        }
    return create_async_engine(database_url, pool_pre_ping=True, **limits)
