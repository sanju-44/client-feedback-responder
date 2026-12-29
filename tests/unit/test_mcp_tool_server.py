from typing import Any

import pytest
from mcp.server.mcpserver import Context, MCPServer

from group_support_bot.adapters import mcp_tool_server
from group_support_bot.adapters.mcp_tool_server import McpToolServer
from group_support_bot.shared.contracts import CodeFile
from group_support_bot.shared.errors import ReasonCode, RetryableError
from tests.unit.fakes import LOGIN_ISSUE


def tool_server_answering(monkeypatch: pytest.MonkeyPatch, answer: Any) -> McpToolServer:
    """An adapter that talks to a server in this process instead of one on the network."""
    server = MCPServer(name="test")

    @server.tool(structured_output=False)
    async def unused() -> str:
        return ""

    @server.tool()
    async def find_known_issues(message: str, context: Context) -> dict[str, Any]:
        assert (context.request_context.meta or {})["tenant_id"] == "ten_test"
        if isinstance(answer, Exception):
            raise answer
        return {"result": answer}

    @server.tool()
    async def find_code_files(words: str, context: Context) -> dict[str, Any]:
        assert words == "delivery"
        return await find_known_issues("", context)

    @server.tool()
    async def read_code_file(
        file_name: str, words: str, max_characters: int, context: Context
    ) -> dict[str, Any]:
        assert (file_name, words, max_characters) == ("Fee.java", "delivery", 100)
        return await find_known_issues("", context)

    real_client = mcp_tool_server.Client
    monkeypatch.setattr(mcp_tool_server, "Client", lambda _, **options: real_client(server))
    return McpToolServer("http://tools.test", timeout_seconds=2)


async def test_known_issues_are_read_from_the_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    tool_server = tool_server_answering(monkeypatch, [LOGIN_ISSUE.model_dump()])

    assert await tool_server.find_known_issues("ten_test", "It broke") == [LOGIN_ISSUE]


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (ValueError("a private value"), ReasonCode.DEPENDENCY_UNAVAILABLE),
        ([{"problem": "no solution"}], ReasonCode.TOOL_ANSWER_UNUSABLE),
    ],
)
async def test_failed_or_unusable_answer_can_be_tried_again(
    monkeypatch: pytest.MonkeyPatch, answer: Any, reason: ReasonCode
) -> None:
    with pytest.raises(RetryableError) as raised:
        await tool_server_answering(monkeypatch, answer).find_known_issues("ten_test", "It broke")

    assert raised.value.reason is reason


async def test_unreachable_tool_server_can_be_tried_again() -> None:
    with pytest.raises(RetryableError) as raised:
        await McpToolServer("http://127.0.0.1:1", timeout_seconds=2).find_known_issues("t", "text")

    assert raised.value.reason is ReasonCode.DEPENDENCY_UNAVAILABLE


async def test_code_files_and_their_code_are_read_from_the_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    file = CodeFile(file_name="Fee.java", summary="The delivery fee.", matching_line="class Fee {}")

    searching = tool_server_answering(monkeypatch, [file.model_dump()])
    assert await searching.find_code_files("ten_test", "delivery") == [file]
    monkeypatch.undo()
    reading = tool_server_answering(monkeypatch, "class Fee {}")
    code = await reading.read_code_file("ten_test", "Fee.java", "delivery", 100)
    assert code == "class Fee {}"


async def test_code_file_that_is_gone_is_an_unusable_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(RetryableError) as raised:
        await tool_server_answering(monkeypatch, None).read_code_file(
            "ten_test", "Fee.java", "delivery", 100
        )

    assert raised.value.reason is ReasonCode.TOOL_ANSWER_UNUSABLE
