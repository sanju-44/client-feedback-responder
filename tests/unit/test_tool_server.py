from collections.abc import Iterator
from typing import Any

import pytest
import structlog
from mcp import Client
from mcp.server.mcpserver import MCPServer
from sqlalchemy.exc import OperationalError
from starlette.testclient import TestClient

from group_support_bot.shared.contracts import KnownIssue
from support_tools.server import create_app
from support_tools.settings import get_tool_server_settings
from support_tools.tools.known_issues import register_known_issues
from tests.unit.fakes import LOGIN_ISSUE

LIST_TOOLS = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


class FakeSearch:
    """Knows one issue of one client. Another client finds nothing."""

    async def find(self, tenant_id: str, message: str) -> list[KnownIssue]:
        return [LOGIN_ISSUE] if tenant_id == "ten_test" else []


class BrokenSearch:
    async def find(self, tenant_id: str, message: str) -> list[KnownIssue]:
        raise OperationalError(f"SELECT {message}", {}, Exception("a private value"))


@pytest.fixture(autouse=True)
def tool_server_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("TOOLS_ALLOWED_HOSTS", '["mcp:*"]')
    monkeypatch.setenv("TOOLS_DATABASE_URL", "postgresql+asyncpg://nobody:wrong@127.0.0.1:1/none")
    get_tool_server_settings.cache_clear()
    yield
    get_tool_server_settings.cache_clear()
    structlog.reset_defaults()


def list_tools_status(host: str) -> int:
    with TestClient(create_app(FakeSearch()), base_url=f"http://{host}:8100") as client:
        return client.post("/mcp", json=LIST_TOOLS, headers=MCP_HEADERS).status_code


async def call_find(
    search: FakeSearch | BrokenSearch, tenant_id: str | None
) -> tuple[bool | None, Any]:
    server = MCPServer(name="test")
    register_known_issues(server, search)
    meta = None if tenant_id is None else {"tenant_id": tenant_id}
    async with Client(server) as client:
        answer = await client.call_tool(
            "find_known_issues", {"message": "a private text"}, meta=meta
        )
        return answer.is_error, answer.structured_content


def test_healthz_returns_ok() -> None:
    with TestClient(create_app(FakeSearch())) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_mcp_call_with_an_allowed_host_is_answered() -> None:
    assert list_tools_status("mcp") == 200


def test_mcp_call_with_another_host_is_refused() -> None:
    assert list_tools_status("attacker.test") == 421


async def test_known_issue_is_found_for_its_own_client_only() -> None:
    assert await call_find(FakeSearch(), "ten_test") == (
        False,
        {"result": [LOGIN_ISSUE.model_dump()]},
    )
    assert await call_find(FakeSearch(), "ten_other") == (False, {"result": []})


@pytest.mark.parametrize("tenant_id", [None, ""])
async def test_call_without_a_client_is_refused(tenant_id: str | None) -> None:
    is_error, _ = await call_find(FakeSearch(), tenant_id)

    assert is_error


async def test_model_cannot_see_or_set_the_client() -> None:
    server = MCPServer(name="test")
    register_known_issues(server, FakeSearch())
    async with Client(server) as client:
        (tool,) = (await client.list_tools()).tools

    assert list(tool.input_schema["properties"]) == ["message"]


async def test_unreachable_database_is_an_error_that_quotes_nothing(
    capfd: pytest.CaptureFixture[str],
) -> None:
    is_error, _ = await call_find(BrokenSearch(), "ten_test")

    assert is_error
    captured = capfd.readouterr()
    assert "tool.failed" in captured.out
    assert "private" not in captured.out + captured.err
