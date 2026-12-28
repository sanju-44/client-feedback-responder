"""The MCP server that gives the model its data tools."""

from http import HTTPStatus

import httpx


async def is_tool_server_reachable(client: httpx.AsyncClient, tool_server_url: str) -> bool:
    """Whether the MCP server's process answers."""
    try:
        response = await client.get(f"{tool_server_url}/healthz")
    except httpx.HTTPError:
        return False
    return response.status_code == HTTPStatus.OK
