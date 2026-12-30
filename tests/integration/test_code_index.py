from collections.abc import AsyncIterator, Sequence
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from group_support_bot.adapters.message_repository import MessageRepository
from support_tools import index_code
from support_tools.clients.code_index import CodeIndex
from support_tools.clients.database import create_engine
from support_tools.clients.embedding_model import create_embedding_model
from support_tools.settings import get_tool_server_settings
from tests.integration.conftest import TEST_DATABASE_URL
from tests.integration.test_known_issues import saved_tenant

pytestmark = pytest.mark.integration

FILES = {
    "Fee.java": ["class Order", "the delivery of an order", "an order that weighs a lot"],
    "Tax.java": ["class Order", "the tax rate of an order"],
    "Zone.java": ["class Order", "the delivery of an order by zone"],
}


class FakeEmbedder:
    """Knows one meaning: texts about taxes are close to each other, and so are all the others."""

    def __init__(self, model_name: str = "test-model", fails_at: str | None = None) -> None:
        self.model_name = model_name
        self._fails_at = fails_at
        self.embedded: list[str] = []

    async def embed_question(self, text: str) -> list[float]:
        return self._embed(text)

    async def embed_code(self, file_name: str, chunks: Sequence[str]) -> list[list[float]]:
        if file_name == self._fails_at:
            raise OSError
        self.embedded += chunks
        return [self._embed(chunk) for chunk in chunks]

    def _embed(self, text: str) -> list[float]:
        is_about_taxes = "tax" in text or "VAT" in text
        return [float(is_about_taxes), float(not is_about_taxes), *[0.0] * 766]


@pytest.fixture
async def engine(migrated_database: None) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(TEST_DATABASE_URL, timeout_seconds=5)
    yield engine
    await engine.dispose()


async def names_found(index: CodeIndex, tenant_id: str, question: str, limit: int = 8) -> list[str]:
    found = await index.find(tenant_id, question, limit)
    assert found is not None
    return found


async def test_files_are_found_by_their_words(
    engine: AsyncEngine, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    index = CodeIndex(engine, FakeEmbedder())
    await index.update(tenant_id, FILES.items())

    # By their meaning, all three are alike, which gives Fee, Tax, Zone. A rare word tells more than
    # a common one, and puts Zone above Tax.
    assert await names_found(index, tenant_id, "zone order") == [
        "Fee.java",
        "Zone.java",
        "Tax.java",
    ]
    assert await names_found(index, tenant_id, "zone", limit=1) == ["Zone.java"]


async def test_files_are_found_by_their_meaning(
    engine: AsyncEngine, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    index = CodeIndex(engine, FakeEmbedder())
    await index.update(tenant_id, FILES.items())

    # The code has no such word.
    assert await names_found(index, tenant_id, "VAT", limit=1) == ["Tax.java"]


async def test_only_what_changed_is_embedded_again(
    engine: AsyncEngine, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    embedder = FakeEmbedder()
    index = CodeIndex(engine, embedder)

    assert await index.update(tenant_id, FILES.items()) == 3
    assert len(embedder.embedded) == 7
    embedder.embedded.clear()
    assert await index.update(tenant_id, FILES.items()) == 0
    changed = {"Fee.java": ["a discount", *FILES["Fee.java"]], "Zone.java": FILES["Zone.java"]}
    assert await index.update(tenant_id, changed.items()) == 2
    assert embedder.embedded == ["a discount"]

    assert await names_found(index, tenant_id, "discount") == ["Fee.java", "Zone.java"]


async def test_another_model_embeds_everything_again(
    engine: AsyncEngine, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    await CodeIndex(engine, FakeEmbedder()).update(tenant_id, FILES.items())
    embedder = FakeEmbedder("other-model")

    assert await CodeIndex(engine, embedder).update(tenant_id, FILES.items()) == 3
    assert len(embedder.embedded) == 7


async def test_run_that_stopped_goes_on_later(
    engine: AsyncEngine, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    with pytest.raises(OSError):
        await CodeIndex(engine, FakeEmbedder(fails_at="Tax.java")).update(tenant_id, FILES.items())

    assert await CodeIndex(engine, FakeEmbedder()).update(tenant_id, FILES.items()) == 2


async def test_chunk_from_before_the_embeddings_is_found_and_then_embedded(
    engine: AsyncEngine, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO code_chunks (tenant_id, file_name, chunk_number, words, name_words) "
                "VALUES (:tenant_id, 'Fee.java', 0, '{deliv}', '{fee}')"
            ),
            {"tenant_id": tenant_id},
        )
    index = CodeIndex(engine, FakeEmbedder())

    assert await names_found(index, tenant_id, "delivery") == ["Fee.java"]
    assert await names_found(index, tenant_id, "VAT") == []
    assert await index.update(tenant_id, [("Fee.java", ["the delivery"])]) == 1
    assert await names_found(index, tenant_id, "VAT") == ["Fee.java"]


async def test_clients_never_see_each_others_code(
    engine: AsyncEngine, repository: MessageRepository
) -> None:
    tenant_id = await saved_tenant(repository)
    other_tenant_id = await saved_tenant(repository)
    index = CodeIndex(engine, FakeEmbedder())
    await index.update(tenant_id, FILES.items())

    assert await index.find(other_tenant_id, "delivery", 8) is None

    await index.update(other_tenant_id, [("Own.java", ["the delivery"])])
    assert await names_found(index, other_tenant_id, "delivery of tax") == ["Own.java"]
    await index.update(other_tenant_id, [])
    assert len(await names_found(index, tenant_id, "delivery")) == len(FILES)


async def test_command_indexes_the_folder_of_each_client_with_the_real_model(
    engine: AsyncEngine,
    repository: MessageRepository,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    tenant_id = await saved_tenant(repository)
    (tmp_path / "shop").mkdir()
    for file_name, code in (
        ("Address.java", "class Address { String street() { return street; } }"),
        ("parcel.py", "def is_allowed(grams: int) -> bool:\n    return grams <= 20_000"),
        ("customer.js", "export const fullName = (first, last) => `${first} ${last}`;"),
        ("weight.py", '"""The weight of an order."""'),
    ):
        (tmp_path / "shop" / file_name).write_text(code, encoding="utf-8")
    (tmp_path / "notes.txt").write_text("weight", encoding="utf-8")
    monkeypatch.setenv("TOOLS_DATABASE_URL", TEST_DATABASE_URL)
    monkeypatch.setenv("TOOLS_EMBEDDING_MODEL_URL", "http://localhost:11434")
    monkeypatch.setenv("TOOLS_EMBEDDING_MODEL_NAME", "embeddinggemma-2:270m-q8_0-text")
    monkeypatch.setenv("TOOLS_CODE_FOLDER_BY_TENANT", f'{{"{tenant_id}": "{tmp_path.as_posix()}"}}')
    get_tool_server_settings.cache_clear()
    try:
        await index_code.index_code()
        index = CodeIndex(engine, create_embedding_model(get_tool_server_settings()))
    finally:
        get_tool_server_settings.cache_clear()

    found = await names_found(index, tenant_id, "It says my order is too heavy")
    assert found[0] == "shop/parcel.py"
    assert sorted(found) == ["shop/Address.java", "shop/customer.js", "shop/parcel.py"]
