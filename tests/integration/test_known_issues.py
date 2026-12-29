import uuid

import asyncpg
import pytest

from group_support_bot.adapters.db.session import create_engine
from group_support_bot.adapters.known_issue_repository import KnownIssueRepository
from group_support_bot.adapters.message_repository import MessageRepository
from group_support_bot.app import wiring
from group_support_bot.shared.contracts import ChannelName, Group, KnownIssue
from support_tools.clients.known_issue_reader import KnownIssueReader
from tests.integration.conftest import TEST_DATABASE_URL
from tests.unit.fakes import LOGIN_ISSUE

pytestmark = pytest.mark.integration

EXPORT_ISSUE = KnownIssue(
    known_issue_id="excel-export-empty",
    problem="The Excel export is an empty file",
    solution="Choose a date range.",
)
TOOLS_LOGIN = "postgresql://support_tools:support-tools-local@localhost:5432/group_support_bot"


async def saved_tenant(repository: MessageRepository) -> str:
    unique = uuid.uuid4().hex
    group = Group(
        group_id=f"grp_{unique}",
        tenant_id=f"ten_{unique}",
        channel=ChannelName.SIMULATOR,
        channel_group_id=f"grp_{unique}",
        name="Test group",
        members=(),
    )
    await repository.save_group(group, tenant_name="Test client")
    return group.tenant_id


async def test_known_issues_are_found_likeliest_first_and_for_their_client_only(
    repository: MessageRepository,
) -> None:
    tenant_id = await saved_tenant(repository)
    other_tenant_id = await saved_tenant(repository)
    engine = create_engine(TEST_DATABASE_URL, pool_size=1)
    try:
        known_issues = KnownIssueRepository(engine)
        await known_issues.replace_all(tenant_id, [LOGIN_ISSUE])
        await known_issues.replace_all(tenant_id, [EXPORT_ISSUE, LOGIN_ISSUE])
        reader = KnownIssueReader(engine, limit=10)

        found = await reader.find(
            tenant_id, "I can't log in: the login page has an error; it's \\ odd"
        )

        assert found == [LOGIN_ISSUE, EXPORT_ISSUE]
        assert await KnownIssueReader(engine, limit=1).find(tenant_id, "excel file") == [
            EXPORT_ISSUE
        ]
        assert await reader.find(other_tenant_id, "login error") == []
    finally:
        await engine.dispose()


async def test_running_tool_server_answers_the_bot() -> None:
    """Uses the local stack's own database: a client that does not exist has no known issues."""
    assert await wiring.get_known_issue_source().find_known_issues("ten_nobody", "It broke") == []


async def test_running_tool_server_shows_code_to_its_own_client_only() -> None:
    tool_server = wiring.get_known_issue_source()

    found_files = await tool_server.find_code_files("ten_demo", "delivery fee")

    assert found_files is not None
    assert found_files[0].file_name == "pricing/delivery/DeliveryFee.java"
    assert "class DeliveryFee" in await tool_server.read_code_file(
        "ten_demo", "pricing/delivery/DeliveryFee.java", "delivery fee", 5000
    )
    assert await tool_server.find_code_files("ten_nobody", "delivery fee") is None


async def test_tool_servers_login_cannot_read_or_change_anything_else() -> None:
    connection = await asyncpg.connect(TOOLS_LOGIN)
    try:
        for statement in (
            "SELECT * FROM messages",
            "SELECT * FROM group_members",
            "DELETE FROM known_issues",
            "UPDATE code_chunks SET tenant_id = tenant_id",
        ):
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await connection.execute(statement)
    finally:
        await connection.close()
