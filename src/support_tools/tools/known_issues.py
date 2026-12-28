"""The tool that finds a client's known issues."""

from typing import Protocol

import structlog
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy.exc import SQLAlchemyError

from group_support_bot.shared.contracts import KnownIssue
from group_support_bot.shared.log_events import LogEvent, scrub_error


class KnownIssueSearch(Protocol):
    async def find(self, tenant_id: str, message: str) -> list[KnownIssue]: ...


def register_known_issues(server: MCPServer, search: KnownIssueSearch) -> None:
    """Adds `find_known_issues` to the server."""

    @server.tool()
    async def find_known_issues(message: str, context: Context) -> list[KnownIssue]:
        """Known problems that may match a reported one, each with its solution."""
        try:
            return await search.find(_tenant_id(context), message)
        except (SQLAlchemyError, OSError) as error:
            # Its text would quote the message: only its type is logged, and nothing is passed on.
            structlog.get_logger().error(LogEvent.TOOL_FAILED, error_type=scrub_error(error))
            raise ToolError("the known issues cannot be read") from None


def _tenant_id(context: Context) -> str:
    """The client, sent by the bot beside the tool's inputs. The model cannot see or set it."""
    tenant_id = (context.request_context.meta or {}).get("tenant_id")
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ToolError("tenant_id is missing")
    return tenant_id
