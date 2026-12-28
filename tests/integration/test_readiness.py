from collections.abc import AsyncIterator

import pytest

from group_support_bot.app import wiring

pytestmark = pytest.mark.integration


@pytest.fixture
async def local_checks() -> AsyncIterator[dict[str, bool]]:
    yield await wiring.readiness_checks()
    await wiring.close_connections()


@pytest.mark.parametrize("dependency", ["database", "model", "tool_server"])
async def test_local_dependency_is_ready(local_checks: dict[str, bool], dependency: str) -> None:
    assert local_checks[dependency]
