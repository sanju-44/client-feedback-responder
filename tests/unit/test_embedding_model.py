import json
from typing import Any

import httpx
import pytest

from support_tools.clients.code_index import merge_rankings
from support_tools.clients.embedding_model import EmbeddingModel


class FakeOllama:
    """Gives each text its place in the call as its embedding, and remembers the calls."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.url == "http://model.test/api/embed"
        call = json.loads(request.content)
        self.calls.append(call)
        embeddings = [[float(place)] for place, _ in enumerate(call["input"])]
        return httpx.Response(200, json={"embeddings": embeddings})


def model_at(transport: httpx.MockTransport) -> EmbeddingModel:
    client = httpx.AsyncClient(transport=transport)
    return EmbeddingModel(client, "http://model.test", "test-model", context_tokens=100)


async def test_question_and_code_are_asked_for_as_the_model_card_says() -> None:
    ollama = FakeOllama()
    model = model_at(httpx.MockTransport(ollama))

    assert await model.embed_question("Why {this}?") == [0.0]
    assert await model.embed_code("Fee.java", ["int a() { return 1; }"]) == [[0.0]]

    asked, embedded = ollama.calls
    assert asked == {
        "model": "test-model",
        "input": ["task: code retrieval | query: Why {this}?"],
        "options": {"num_ctx": 100},
    }
    assert embedded["input"] == ["title: Fee.java | text: int a() { return 1; }"]


@pytest.mark.parametrize(("chunk_count", "call_sizes"), [(0, []), (16, [16]), (17, [16, 1])])
async def test_many_chunks_are_embedded_in_several_calls(
    chunk_count: int, call_sizes: list[int]
) -> None:
    ollama = FakeOllama()

    embeddings = await model_at(httpx.MockTransport(ollama)).embed_code(
        "Fee.java", ["class A {}"] * chunk_count
    )

    assert len(embeddings) == chunk_count
    assert [len(call["input"]) for call in ollama.calls] == call_sizes


async def test_model_that_is_not_downloaded_is_an_error() -> None:
    missing = httpx.MockTransport(lambda _: httpx.Response(404, json={"error": "not found"}))

    with pytest.raises(httpx.HTTPError):
        await model_at(missing).embed_question("Why?")


def test_files_near_the_top_of_both_rankings_come_first() -> None:
    assert merge_rankings(["a", "b", "c"], ["c", "b", "d"]) == ["c", "b", "a", "d"]
    assert merge_rankings(["a", "b"], []) == ["a", "b"]
    assert merge_rankings([], []) == []
