from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from group_support_bot.adapters.message_repository import MessageRepository
from support_tools import index_code
from support_tools.clients.code_index import CodeIndex
from support_tools.clients.code_reader import split_files
from support_tools.clients.database import create_engine
from support_tools.clients.java_code import words_in
from support_tools.settings import get_tool_server_settings
from tests.integration.conftest import TEST_DATABASE_URL
from tests.integration.test_known_issues import saved_tenant

pytestmark = pytest.mark.integration

FILES = {
    "Fee.java": ["class Order", "the delivery of an order", "an order that weighs a lot"],
    "Tax.java": ["class Order", "the tax rate of an order"],
    "Zone.java": ["class Order", "the delivery of an order by zone"],
}


@pytest.fixture
async def index(migrated_database: None) -> AsyncIterator[CodeIndex]:
    engine = create_engine(TEST_DATABASE_URL, timeout_seconds=5)
    yield CodeIndex(engine)
    await engine.dispose()


async def names_found(index: CodeIndex, tenant_id: str, words: str, limit: int = 8) -> list[str]:
    found = await index.find(tenant_id, words_in(words), limit)
    assert found is not None
    return found.file_names


async def test_files_are_found_likeliest_first(
    index: CodeIndex, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    await index.update(tenant_id, FILES.items())

    # A rare word tells more than a common one, and a word of the file's name most.
    assert await names_found(index, tenant_id, "the order rate") == [
        "Tax.java",
        "Fee.java",
        "Zone.java",
    ]
    assert await names_found(index, tenant_id, "zone, delivery") == ["Zone.java", "Fee.java"]
    assert await names_found(index, tenant_id, "zone, delivery", limit=1) == ["Zone.java"]
    assert await names_found(index, tenant_id, "password") == []
    assert await names_found(index, tenant_id, "") == []


async def test_only_changed_files_are_indexed_again(
    index: CodeIndex, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)

    assert await index.update(tenant_id, FILES.items()) == 3
    assert await index.update(tenant_id, FILES.items()) == 0
    changed = {"Fee.java": ["class Order", "the discount"], "Zone.java": FILES["Zone.java"]}
    assert await index.update(tenant_id, changed.items()) == 2

    assert await names_found(index, tenant_id, "discount") == ["Fee.java"]
    assert await names_found(index, tenant_id, "weighs tax") == []


async def test_clients_never_see_each_others_code(
    index: CodeIndex, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    other_tenant_id = await saved_tenant(repository)
    await index.update(tenant_id, FILES.items())

    assert await index.find(other_tenant_id, words_in("delivery"), 8) is None

    await index.update(other_tenant_id, [("Own.java", ["the delivery"])])
    assert await names_found(index, other_tenant_id, "delivery") == ["Own.java"]
    await index.update(other_tenant_id, [])
    assert await names_found(index, tenant_id, "delivery") == ["Fee.java", "Zone.java"]


async def test_command_indexes_the_folder_of_each_client(
    index: CodeIndex, repository: MessageRepository, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    tenant_id = await saved_tenant(repository)
    (tmp_path / "shop").mkdir()
    (tmp_path / "shop" / "Fee.java").write_text(
        "class Fee { int weightLimit() { return 9; } }", encoding="utf-8"
    )
    (tmp_path / "notes.txt").write_text("weight limit", encoding="utf-8")
    monkeypatch.setenv("TOOLS_DATABASE_URL", TEST_DATABASE_URL)
    monkeypatch.setenv("TOOLS_CODE_FOLDER_BY_TENANT", f'{{"{tenant_id}": "{tmp_path.as_posix()}"}}')
    get_tool_server_settings.cache_clear()
    try:
        await index_code.index_code()
    finally:
        get_tool_server_settings.cache_clear()

    assert await names_found(index, tenant_id, "weight") == ["shop/Fee.java"]
    assert await index.update(tenant_id, split_files(tmp_path)) == 0
