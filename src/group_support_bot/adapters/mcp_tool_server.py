"""The MCP server that gives the model its data tools."""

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


class McpToolServer:
    """A KnownIssueSource that asks our MCP server."""

    def __init__(self, tool_server_url: str, timeout_seconds: float) -> None:
        self._mcp_url = f"{tool_server_url}/mcp"
        self._timeout_seconds = timeout_seconds

    async def find_known_issues(self, tenant_id: str, text: str) -> list[KnownIssue]:
        """Known issues of this client. The client is sent beside the tool's inputs, not in them."""
        try:
            async with Client(
                self._mcp_url, read_timeout_seconds=self._timeout_seconds
            ) as mcp_client:
                answer = await mcp_client.call_tool(
                    "find_known_issues",
                    {"message": text},
                    meta=cast(RequestParamsMeta, {"tenant_id": tenant_id}),
                )
        except (ExceptionGroup, MCPError, OSError) as error:
            raise RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE, type(error).__name__) from error
        if answer.is_error:
            raise RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE)
        try:
            return _KnownIssueAnswer.model_validate(answer.structured_content).result
        except ValidationError as error:
            raise RetryableError(ReasonCode.TOOL_ANSWER_UNUSABLE) from error


async def is_tool_server_reachable(client: httpx.AsyncClient, tool_server_url: str) -> bool:
    """Whether the MCP server's process answers."""
    try:
        response = await client.get(f"{tool_server_url}/healthz")
    except httpx.HTTPError:
        return False
    return response.status_code == HTTPStatus.OK
