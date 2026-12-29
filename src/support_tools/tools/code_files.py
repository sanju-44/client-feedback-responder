"""The tools that show the code of a client's program."""

import asyncio
from collections.abc import Callable
from typing import Protocol

import structlog
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from group_support_bot.shared.contracts import CodeFile
from group_support_bot.shared.log_events import LogEvent, scrub_error
from support_tools.tools.call_context import tenant_id_of


class CodeFolder(Protocol):
    def find_files(self, tenant_id: str, words: str) -> list[CodeFile] | None: ...

    def read_file(self, tenant_id: str, file_name: str) -> str | None: ...


def register_code_files(server: MCPServer, code: CodeFolder) -> None:
    """Adds `find_code_files` and `read_code_file` to the server."""

    @server.tool()
    async def find_code_files(words: str, context: Context) -> list[CodeFile] | None:
        """Files of the client's program that may be about these words, each with what it is for."""
        tenant_id = tenant_id_of(context)
        return await _read_folder(lambda: code.find_files(tenant_id, words))

    @server.tool()
    async def read_code_file(file_name: str, context: Context) -> str | None:
        """The code of one file that find_code_files names."""
        tenant_id = tenant_id_of(context)
        return await _read_folder(lambda: code.read_file(tenant_id, file_name))


async def _read_folder[Found](read: Callable[[], Found]) -> Found:
    try:
        return await asyncio.to_thread(read)
    except OSError as error:
        structlog.get_logger().error(LogEvent.TOOL_FAILED, error_type=scrub_error(error))
        raise ToolError("the code cannot be read") from None
