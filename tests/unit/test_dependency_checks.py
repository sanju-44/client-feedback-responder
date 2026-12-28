from collections.abc import Callable

import httpx
import pytest

from group_support_bot.adapters.mcp_tool_server import is_tool_server_reachable
from group_support_bot.adapters.ollama_model import is_model_ready

MODEL_URL = "http://model.test"
TOOL_SERVER_URL = "http://tools.test"


def client_answering(answer: Callable[[httpx.Request], httpx.Response]) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(answer))


def refuse_connection(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("refused", request=request)


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(200, json={"models": [{"name": "qwen3.5:4b"}]}), True),
        (httpx.Response(200, json={"models": [{"name": "another:1b"}]}), False),
        (httpx.Response(200, json={"models": []}), False),
        (httpx.Response(200, text="not json"), False),
        (httpx.Response(500), False),
    ],
)
async def test_model_is_ready_only_when_it_is_downloaded(
    response: httpx.Response, expected: bool
) -> None:
    async with client_answering(lambda _: response) as client:
        assert await is_model_ready(client, MODEL_URL, "qwen3.5:4b") is expected


@pytest.mark.parametrize(("status", "expected"), [(200, True), (503, False)])
async def test_tool_server_is_reachable_only_when_it_answers_ok(
    status: int, expected: bool
) -> None:
    async with client_answering(lambda _: httpx.Response(status)) as client:
        assert await is_tool_server_reachable(client, TOOL_SERVER_URL) is expected


async def test_refused_connection_is_reported_as_down() -> None:
    async with client_answering(refuse_connection) as client:
        assert not await is_model_ready(client, MODEL_URL, "qwen3.5:4b")
        assert not await is_tool_server_reachable(client, TOOL_SERVER_URL)
