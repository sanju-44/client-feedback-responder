"""A database of its own for the tests, so they never touch, or race with, the running stack."""

import asyncio
import os
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import asyncpg
import pytest

from group_support_bot.adapters.db.session import create_engine
from group_support_bot.adapters.message_repository import MessageRepository

REPOSITORY_FOLDER = Path(__file__).parents[2]
SERVER_URL = "postgresql://group_support_bot:group-support-bot-local@localhost:5432"
TEST_DATABASE = "group_support_bot_test"
TEST_DATABASE_URL = f"{SERVER_URL}/{TEST_DATABASE}".replace("postgresql:", "postgresql+asyncpg:")


async def _run_on_server(*statements: str) -> None:
    connection = await asyncpg.connect(f"{SERVER_URL}/postgres")
    try:
        for statement in statements:
            await connection.execute(statement)
    finally:
        await connection.close()


@pytest.fixture(scope="session")
def migrated_database() -> Iterator[None]:
    """An empty database with every migration applied, removed again at the end."""
    drop = f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)"
    asyncio.run(_run_on_server(drop, f"CREATE DATABASE {TEST_DATABASE}"))
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPOSITORY_FOLDER,
        env=os.environ | {"SUPPORT_DATABASE_URL": TEST_DATABASE_URL},
        check=True,
    )
    yield
    asyncio.run(_run_on_server(drop))


@pytest.fixture
async def repository(migrated_database: None) -> AsyncIterator[MessageRepository]:
    engine = create_engine(TEST_DATABASE_URL, pool_size=2, timeout_seconds=5)
    yield MessageRepository(engine)
    await engine.dispose()
