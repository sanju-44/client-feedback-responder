from collections.abc import Iterator

import pytest
from starlette.testclient import TestClient

from support_tools.server import create_app
from support_tools.settings import get_tool_server_settings

LIST_TOOLS = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


@pytest.fixture(autouse=True)
def tool_server_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("TOOLS_ALLOWED_HOSTS", '["mcp:*"]')
    get_tool_server_settings.cache_clear()
    yield
    get_tool_server_settings.cache_clear()


def list_tools_status(host: str) -> int:
    with TestClient(create_app(), base_url=f"http://{host}:8100") as client:
        return client.post("/mcp", json=LIST_TOOLS, headers=MCP_HEADERS).status_code


def test_healthz_returns_ok() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_mcp_call_with_an_allowed_host_is_answered() -> None:
    assert list_tools_status("mcp") == 200


def test_mcp_call_with_another_host_is_refused() -> None:
    assert list_tools_status("attacker.test") == 421
