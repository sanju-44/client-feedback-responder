"""What the bot sends beside a tool's inputs."""

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError


def tenant_id_of(context: Context) -> str:
    """The client. The model cannot see or set it: it is not one of the tool's inputs."""
    tenant_id = (context.request_context.meta or {}).get("tenant_id")
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ToolError("tenant_id is missing")
    return tenant_id
