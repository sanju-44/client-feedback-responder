import uuid

import pytest

from group_support_bot.adapters.db.session import create_engine
from group_support_bot.adapters.message_repository import MessageRepository
from group_support_bot.app import wiring
from group_support_bot.pipeline.message_flow import FlowResult, process_next_message
from group_support_bot.shared.contracts import (
    Group,
    GroupMember,
    MessageLabel,
    MessageOutcome,
    MessageStatus,
)
from group_support_bot.shared.errors import ReasonCode, RetryableError
from tests.unit.fakes import incoming_message

pytestmark = pytest.mark.integration

ISSUE_WITH_REPLY = MessageOutcome(label=MessageLabel.ISSUE, needs_person=True, reply_text="Noted")


async def saved_group(repository: MessageRepository) -> Group:
    """A group of its own client, so tests do not see each other's messages."""
    unique = uuid.uuid4().hex
    asha = GroupMember(member_id="asha", name="Asha", gets_reply=True)
    group = Group(
        group_id=f"grp_{unique}", tenant_id=f"ten_{unique}", name="Test group", members=(asha,)
    )
    await repository.save_group(group, tenant_name="Test client")
    return group


async def test_group_is_found_with_exactly_the_members_saved_last(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    meera = GroupMember(member_id="meera", name="Meera", gets_reply=False)
    changed = group.model_copy(update={"members": (meera,)})

    await repository.save_group(changed, tenant_name="Test client")

    assert await repository.find_group(group.group_id) == changed
    assert await repository.find_group("grp_unknown") is None


async def test_repeated_message_is_saved_once(repository: MessageRepository) -> None:
    group = await saved_group(repository)

    first = await repository.save_message(group, incoming_message(), gets_reply=True)
    second = await repository.save_message(group, incoming_message("changed"), gets_reply=True)

    assert second == first
    assert await repository.list_messages(group, limit=10) == [first]


async def test_message_never_gets_a_second_reply(repository: MessageRepository) -> None:
    group = await saved_group(repository)
    message = await repository.save_message(group, incoming_message(), gets_reply=True)

    await repository.save_outcome(message, ISSUE_WITH_REPLY)
    await repository.save_outcome(message, ISSUE_WITH_REPLY)

    issue, reply = await repository.list_messages(group, limit=10)
    assert (issue.status, issue.label, issue.needs_person) == (
        MessageStatus.DONE,
        MessageLabel.ISSUE,
        True,
    )
    assert reply.is_from_bot
    assert reply.reply_to_message_id == issue.message_id


async def test_group_never_shows_another_clients_messages(repository: MessageRepository) -> None:
    group = await saved_group(repository)
    other_group = await saved_group(repository)
    message = await repository.save_message(other_group, incoming_message(), gets_reply=True)
    await repository.save_outcome(message, ISSUE_WITH_REPLY)

    assert await repository.list_messages(group, limit=10) == []


async def test_failed_attempts_are_counted(repository: MessageRepository) -> None:
    group = await saved_group(repository)
    message = await repository.save_message(group, incoming_message(), gets_reply=True)

    assert await repository.count_failed_attempt(message) == 1
    assert await repository.count_failed_attempt(message) == 2
    await repository.save_outcome(message, MessageOutcome(label=None, needs_person=True))


async def test_unreachable_database_can_be_tried_again() -> None:
    engine = create_engine("postgresql+asyncpg://nobody:wrong@127.0.0.1:1/none", pool_size=1)
    try:
        with pytest.raises(RetryableError) as raised:
            await MessageRepository(engine).find_group("grp_test")
    finally:
        await engine.dispose()

    assert raised.value.reason is ReasonCode.DEPENDENCY_UNAVAILABLE


async def test_real_model_sorts_an_issue_and_the_reply_is_posted(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    await repository.save_message(
        group, incoming_message("The login page shows error 500 for everyone"), gets_reply=True
    )
    try:
        result = FlowResult.FINISHED
        while result is not FlowResult.NOTHING_WAITING:
            result = await process_next_message(repository, wiring.get_language_model(), 1)
    finally:
        await wiring.close_connections()

    issue, reply = await repository.list_messages(group, limit=10)
    assert issue.label is MessageLabel.ISSUE
    assert reply.reply_to_message_id == issue.message_id
