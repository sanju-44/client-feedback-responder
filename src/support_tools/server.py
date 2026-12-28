"""The MCP server: `uvicorn support_tools.server:app`. Tools are served at /mcp.

It has no tools yet. Each one is added with the `add-mcp-tool` skill.
"""

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from support_tools.settings import get_tool_server_settings


async def healthz(_: Request) -> Response:
    """The process is alive. The bot's /readyz reads this."""
    return JSONResponse({"status": "ok"})


def create_app() -> Starlette:
    """The MCP server as a web application. Stateless: any copy can answer any call."""
    server = MCPServer(name="support-tools")
    server.custom_route("/healthz", methods=["GET"])(healthz)
    return server.streamable_http_app(
        stateless_http=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=get_tool_server_settings().allowed_hosts
        ),
    )


app = create_app()
