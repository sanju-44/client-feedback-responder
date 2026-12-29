"""The MCP server that gives the model its data tools."""

from collections.abc import Mapping
from http import HTTPStatus
from typing import cast

import httpx
from mcp import Client, MCPError
from mcp.types import RequestParamsMeta
from pydantic import BaseModel, ValidationError

from group_support_bot.shared.contracts import KnownIssue
from group_support_bot.shared.errors import ReasonCode, RetryableError


class _KnownIssueAnswer(BaseModel):
    result: list[KnownIssue]


class _CodeFilesAnswer(BaseModel):
    result: list[str] | None


class _CodeAnswer(BaseModel):
    result: str


class McpToolServer:
    """A KnownIssueSource and a CodeSource that asks our MCP server. The client is sent beside a
    tool's inputs, not in them.
    """

    def __init__(self, tool_server_url: str, timeout_seconds: float) -> None:
        self._mcp_url = f"{tool_server_url}/mcp"
        self._timeout_seconds = timeout_seconds

    async def find_known_issues(self, tenant_id: str, text: str) -> list[KnownIssue]:
        """Known issues of this client that may match the text."""
        answer = await self._call(
            "find_known_issues", {"message": text}, tenant_id, _KnownIssueAnswer
        )
        return answer.result

    async def find_code_files(self, tenant_id: str, words: str, max_files: int) -> list[str] | None:
        """The names of files that may be about these words. None when the client has no code."""
        inputs: dict[str, str | int] = {"words": words, "max_files": max_files}
        return (await self._call("find_code_files", inputs, tenant_id, _CodeFilesAnswer)).result

    async def read_code_file(
        self, tenant_id: str, file_name: str, words: str, max_characters: int
    ) -> str:
        """The code of one file, or of a longer one its methods that are about these words. A file
        that is gone is an unusable answer.
        """
        inputs: dict[str, str | int] = {
            "file_name": file_name,
            "words": words,
            "max_characters": max_characters,
        }
        return (await self._call("read_code_file", inputs, tenant_id, _CodeAnswer)).result

    async def _call[Answer: BaseModel](
        self,
        tool_name: str,
        inputs: Mapping[str, str | int],
        tenant_id: str,
        answer_type: type[Answer],
    ) -> Answer:
        try:
            async with Client(
                self._mcp_url, read_timeout_seconds=self._timeout_seconds
            ) as mcp_client:
                answer = await mcp_client.call_tool(
                    tool_name, dict(inputs), meta=cast(RequestParamsMeta, {"tenant_id": tenant_id})
                )
        except (ExceptionGroup, MCPError, OSError) as error:
            raise RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE, type(error).__name__) from error
        if answer.is_error:
            raise RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE)
        try:
            return answer_type.model_validate(answer.structured_content)
        except ValidationError as error:
            raise RetryableError(ReasonCode.TOOL_ANSWER_UNUSABLE) from error


async def is_tool_server_reachable(client: httpx.AsyncClient, tool_server_url: str) -> bool:
    """Whether the MCP server's process answers."""
    try:
        response = await client.get(f"{tool_server_url}/healthz")
    except httpx.HTTPError:
        return False
    return response.status_code == HTTPStatus.OK
