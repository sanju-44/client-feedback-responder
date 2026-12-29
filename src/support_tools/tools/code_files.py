"""The tools that show the code of a client's program."""

from collections.abc import Awaitable
from typing import Protocol

import httpx
import structlog
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import PositiveInt
from sqlalchemy.exc import SQLAlchemyError

from group_support_bot.shared.log_events import LogEvent, scrub_error
from support_tools.tools.call_context import tenant_id_of


class CodeFolder(Protocol):
    async def find_files(self, tenant_id: str, words: str, max_files: int) -> list[str] | None: ...

    async def read_file(
        self, tenant_id: str, file_name: str, words: str, max_characters: int
    ) -> str | None: ...


def register_code_files(server: MCPServer, code: CodeFolder) -> None:
    """Adds `find_code_files` and `read_code_file` to the server."""

    @server.tool()
    async def find_code_files(
        words: str, max_files: PositiveInt, context: Context
    ) -> list[str] | None:
        """The names of files of the client's program that may be about these words."""
        return await _read_code(code.find_files(tenant_id_of(context), words, max_files))

    @server.tool()
    async def read_code_file(
        file_name: str, words: str, max_characters: PositiveInt, context: Context
    ) -> str | None:
        """The code of one file that find_code_files names, or of a longer file its methods that are
        about these words.
        """
        return await _read_code(
            code.read_file(tenant_id_of(context), file_name, words, max_characters)
        )


async def _read_code[Found](reading: Awaitable[Found]) -> Found:
    try:
        return await reading
    except (SQLAlchemyError, httpx.HTTPError, OSError) as error:
        # Its text would quote the words: only its type is logged, and nothing is passed on.
        structlog.get_logger().error(LogEvent.TOOL_FAILED, error_type=scrub_error(error))
        raise ToolError("the code cannot be read") from None
