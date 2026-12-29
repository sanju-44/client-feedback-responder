"""The MCP server: `uvicorn --factory support_tools.server:create_app`. Tools are at /mcp.

Each tool is added with the `add-mcp-tool` skill.
"""

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from group_support_bot.shared.logging import configure_logging
from group_support_bot.shared.settings import LogLevel
from support_tools.clients.code_index import CodeIndex
from support_tools.clients.code_reader import CodeReader
from support_tools.clients.database import create_engine
from support_tools.clients.embedding_model import create_embedding_model
from support_tools.clients.known_issue_reader import KnownIssueReader
from support_tools.settings import get_tool_server_settings
from support_tools.tools.code_files import register_code_files
from support_tools.tools.known_issues import KnownIssueSearch, register_known_issues


async def healthz(_: Request) -> Response:
    """The process is alive. The bot's /readyz reads this."""
    return JSONResponse({"status": "ok"})


def create_app(search: KnownIssueSearch | None = None) -> Starlette:
    """The MCP server as a web application. Stateless: any copy can answer any call."""
    # Before MCPServer exists: it would set up a log of its own that quotes errors in full.
    configure_logging(LogLevel.INFO)
    settings = get_tool_server_settings()
    server = MCPServer(name="support-tools")
    server.custom_route("/healthz", methods=["GET"])(healthz)
    engine = create_engine(settings.database_url, settings.database_timeout_seconds)
    register_known_issues(server, search or KnownIssueReader(engine, settings.known_issue_limit))
    index = CodeIndex(engine, create_embedding_model(settings))
    register_code_files(server, CodeReader(settings.code_folder_by_tenant, index))
    return server.streamable_http_app(
        stateless_http=True,
        transport_security=TransportSecuritySettings(allowed_hosts=settings.allowed_hosts),
    )
