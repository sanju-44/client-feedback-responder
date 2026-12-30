from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import structlog
from mcp import Client
from mcp.server.mcpserver import MCPServer
from sqlalchemy.exc import OperationalError
from starlette.testclient import TestClient

from group_support_bot.shared.contracts import KnownIssue
from support_tools.clients.code_reader import CodeReader, split_files
from support_tools.server import create_app
from support_tools.settings import get_tool_server_settings
from support_tools.tools.code_files import CodeFolder, register_code_files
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
    monkeypatch.setenv("TOOLS_EMBEDDING_MODEL_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("TOOLS_EMBEDDING_MODEL_NAME", "test-model")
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


class FakeIndex:
    """Finds the same files for every question."""

    def __init__(self, *file_names: str) -> None:
        self._file_names = file_names

    async def find(self, tenant_id: str, question: str, limit: int) -> list[str] | None:
        return list(self._file_names[:limit]) or None


@pytest.fixture
def program(tmp_path: Path) -> Path:
    """One client's program. Beside its folder is a file that nobody may read."""
    (tmp_path / "secret.java").write_text("a private value", encoding="utf-8")
    folder = tmp_path / "program"
    (folder / "delivery").mkdir(parents=True)
    (folder / "delivery" / "Fee.java").write_text("class Fee {}", encoding="utf-8")
    (folder / "Main.java").write_text("class Main { void a() {} }", encoding="utf-8")
    (folder / "Plain.java").write_text("class Plain {}", encoding="utf-8")
    (folder / "fees.py").write_text("FEE = 5", encoding="utf-8")
    (folder / "fees.js").write_text("const FEE = 5;", encoding="utf-8")
    (folder / "notes.txt").write_text("a private value", encoding="utf-8")
    return folder


def code_reader(program: Path, *found: str) -> CodeReader:
    return CodeReader({"ten_test": program}, FakeIndex(*found))


class BrokenIndex:
    def __init__(self, error: Exception) -> None:
        self._error = error

    async def find(self, tenant_id: str, question: str, limit: int) -> list[str] | None:
        raise self._error


async def call_code_tool(
    code: CodeFolder, tool_name: str, inputs: dict[str, str | int], tenant_id: str = "ten_test"
) -> tuple[bool | None, Any]:
    server = MCPServer(name="test")
    register_code_files(server, code)
    async with Client(server) as client:
        answer = await client.call_tool(tool_name, dict(inputs), meta={"tenant_id": tenant_id})
        return answer.is_error, answer.structured_content


def test_every_code_file_of_the_clients_own_is_split(program: Path) -> None:
    (program / "delivery" / "__init__.py").write_text('"""Delivery."""', encoding="utf-8")
    for foreign in ("node_modules/a.js", "web/dist/a.js", ".venv/a.py", "venv/a.py", "a.min.js"):
        (program / foreign).parent.mkdir(parents=True, exist_ok=True)
        (program / foreign).write_text("A = 1", encoding="utf-8")

    chunks_by_file = dict(split_files(program, chunk_max_characters=100))

    assert chunks_by_file == {
        "Main.java": ["class Main {  }", "void a() {}"],
        "Plain.java": ["class Plain {}"],
        "delivery/Fee.java": ["class Fee {}"],
        "delivery/__init__.py": [],
        "fees.js": ["const FEE = 5;"],
        "fees.py": ["FEE = 5"],
    }


async def test_code_files_are_found_in_the_order_of_the_index(program: Path) -> None:
    code = code_reader(program, "Plain.java", "delivery/Fee.java", "Main.java")

    answer = await call_code_tool(code, "find_code_files", {"words": "limits", "max_files": 2})

    assert answer == (False, {"result": ["Plain.java", "delivery/Fee.java"]})


async def test_file_that_is_gone_since_the_index_was_made_is_not_found(program: Path) -> None:
    code = code_reader(program, "Gone.java", "Plain.java")

    answer = await call_code_tool(code, "find_code_files", {"words": "limits", "max_files": 2})

    assert answer == (False, {"result": ["Plain.java"]})


async def test_client_without_a_folder_has_no_code(program: Path) -> None:
    code = code_reader(program, "Plain.java")

    answer = await call_code_tool(
        code, "find_code_files", {"words": "delivery", "max_files": 2}, "ten_other"
    )

    assert answer == (False, {"result": None})


async def test_code_that_is_not_in_the_index_is_no_code_and_is_logged(
    program: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    answer = await call_code_tool(
        code_reader(program), "find_code_files", {"words": "private", "max_files": 2}
    )

    assert answer == (False, {"result": None})
    captured = capfd.readouterr()
    assert "code.not_indexed" in captured.out
    assert "private" not in captured.out + captured.err


@pytest.mark.parametrize(
    ("file_name", "tenant_id", "expected"),
    [
        ("Plain.java", "ten_test", "class Plain {}"),
        ("Plain.java", "ten_other", None),
        ("fees.py", "ten_test", "FEE = 5"),
        ("fees.js", "ten_test", "const FEE = 5;"),
        ("Unknown.java", "ten_test", None),
        ("delivery", "ten_test", None),
        ("notes.txt", "ten_test", None),
        ("../secret.java", "ten_test", None),
        ("delivery/../../secret.java", "ten_test", None),
        ("{outside}/secret.java", "ten_test", None),
    ],
)
async def test_only_a_code_file_in_the_clients_folder_is_read(
    program: Path, file_name: str, tenant_id: str, expected: str | None
) -> None:
    inputs: dict[str, str | int] = {
        "file_name": file_name.format(outside=program.parent.as_posix()),
        "words": "",
        "max_characters": 100,
    }

    answer = await call_code_tool(code_reader(program), "read_code_file", inputs, tenant_id)

    assert answer == (False, {"result": expected})


async def test_longer_file_is_shortened(program: Path) -> None:
    inputs: dict[str, str | int] = {"file_name": "Main.java", "words": "", "max_characters": 20}

    _, answer = await call_code_tool(code_reader(program), "read_code_file", inputs)

    assert len(answer["result"]) <= 20


@pytest.mark.parametrize(
    "error",
    [
        PermissionError("a private value"),
        OperationalError("SELECT", {}, Exception("a private value")),
        httpx.ConnectError("a private value"),
    ],
)
async def test_unreadable_code_is_an_error_that_quotes_nothing(
    program: Path, error: Exception, capfd: pytest.CaptureFixture[str]
) -> None:
    code = CodeReader({"ten_test": program}, BrokenIndex(error))

    is_error, _ = await call_code_tool(code, "find_code_files", {"words": "fee", "max_files": 2})

    assert is_error
    captured = capfd.readouterr()
    assert "tool.failed" in captured.out
    assert "private" not in captured.out + captured.err


async def test_model_cannot_see_or_set_the_client_of_the_code(program: Path) -> None:
    server = MCPServer(name="test")
    register_code_files(server, code_reader(program))
    async with Client(server) as client:
        tools = (await client.list_tools()).tools

    inputs_by_tool = {tool.name: list(tool.input_schema.get("properties", {})) for tool in tools}
    assert inputs_by_tool == {
        "find_code_files": ["words", "max_files"],
        "read_code_file": ["file_name", "words", "max_characters"],
    }
