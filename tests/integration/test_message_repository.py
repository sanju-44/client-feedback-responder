import uuid

import pytest

from group_support_bot.adapters.db.session import create_engine
from group_support_bot.adapters.message_repository import MessageRepository
from group_support_bot.app import wiring
from group_support_bot.pipeline.message_flow import FlowResult, process_next_message
from group_support_bot.shared.contracts import (
    ChannelName,
    DeliveryStatus,
    FailedDelivery,
    Group,
    GroupMember,
    MessageLabel,
    MessageOutcome,
    MessageStatus,
    StoredMessage,
)
from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.settings import get_settings
from tests.unit.fakes import JPEG_IMAGE, PNG_IMAGE, FakeSource, incoming_message

pytestmark = pytest.mark.integration

ISSUE_WITH_REPLY = MessageOutcome(
    label=MessageLabel.ISSUE,
    needs_person=False,
    reply_text="Noted",
    reply_delivery=DeliveryStatus.WAITING,
)


async def saved_group(repository: MessageRepository) -> Group:
    """A group of its own client, so tests do not see each other's messages."""
    unique = uuid.uuid4().hex
    asha = GroupMember(member_id="asha", name="Asha", gets_reply=True)
    group = Group(
        group_id=f"grp_{unique}",
        tenant_id=f"ten_{unique}",
        channel=ChannelName.WHATSAPP,
        channel_group_id=f"channel_{unique}",
        name="Test group",
        members=(asha,),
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
    assert (
        await repository.find_channel_group(ChannelName.WHATSAPP, group.channel_group_id) == changed
    )
    assert (
        await repository.find_channel_group(ChannelName.SIMULATOR, group.channel_group_id) is None
    )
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
        False,
    )
    assert reply.is_from_bot
    assert reply.reply_to_message_id == issue.message_id


async def test_people_can_answer_a_message_that_the_bot_answered(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    issue = await repository.save_message(group, incoming_message(), gets_reply=True)
    await repository.save_outcome(issue, ISSUE_WITH_REPLY)

    for channel_message_id in ("m2", "m3"):
        await repository.save_message(
            group,
            incoming_message(
                channel_message_id=channel_message_id, reply_to_message_id=issue.message_id
            ),
            gets_reply=True,
        )

    _, *answers = await repository.list_messages(group, limit=10)
    assert [answer.is_from_bot for answer in answers] == [True, False, False]
    assert {answer.reply_to_message_id for answer in answers} == {issue.message_id}


async def test_message_is_found_in_its_own_group_only(repository: MessageRepository) -> None:
    group = await saved_group(repository)
    other = await saved_group(repository)
    message = await repository.save_message(group, incoming_message(), gets_reply=True)

    async def found_in(place: Group) -> StoredMessage | None:
        return await repository.find_message(place.tenant_id, place.group_id, message.message_id)

    assert await found_in(group) == message
    assert await found_in(other) is None


async def test_messages_replies_and_images_are_deleted_in_their_own_group_only(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    other = await saved_group(repository)
    photo = await repository.save_message(group, incoming_message(image=PNG_IMAGE), gets_reply=True)
    await repository.save_outcome(photo, ISSUE_WITH_REPLY)
    kept = await repository.save_message(other, incoming_message(image=PNG_IMAGE), gets_reply=True)

    assert await repository.delete_messages(group) == 2
    assert await repository.delete_messages(group) == 0

    assert await repository.list_messages(group, limit=10) == []
    assert await repository.find_image(group.tenant_id, group.group_id, photo.message_id) is None
    assert await repository.find_group(group.group_id) == group
    assert await repository.list_messages(other, limit=10) == [kept]
    assert (
        await repository.find_image(other.tenant_id, other.group_id, kept.message_id) == PNG_IMAGE
    )


async def test_message_deleted_while_it_is_sorted_gets_no_reply(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    message = await repository.save_message(group, incoming_message(), gets_reply=True)
    await repository.delete_messages(group)

    await repository.save_outcome(message, ISSUE_WITH_REPLY)

    assert await repository.list_messages(group, limit=10) == []


async def test_image_is_saved_once_and_shown_in_its_own_group_only(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    other = await saved_group(repository)

    message = await repository.save_message(
        group, incoming_message("", image=PNG_IMAGE), gets_reply=True
    )
    repeated = await repository.save_message(
        group, incoming_message("", image=JPEG_IMAGE), gets_reply=True
    )

    async def image_in(place: Group) -> bytes | None:
        return await repository.find_image(place.tenant_id, place.group_id, message.message_id)

    assert repeated == message
    assert message.has_image
    assert await image_in(group) == PNG_IMAGE
    assert await image_in(other) is None


async def test_what_an_image_shows_is_kept_for_the_replies_to_it(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    message = await repository.save_message(
        group, incoming_message("", image=PNG_IMAGE), gets_reply=True
    )
    assert message.image_description is None

    await repository.save_image_description(message, "An error page")

    found = await repository.find_message(group.tenant_id, group.group_id, message.message_id)
    assert found == message.model_copy(update={"image_description": "An error page"})


async def test_group_never_shows_another_clients_messages(repository: MessageRepository) -> None:
    group = await saved_group(repository)
    other_group = await saved_group(repository)
    message = await repository.save_message(other_group, incoming_message(), gets_reply=True)
    await repository.save_outcome(message, ISSUE_WITH_REPLY)

    assert await repository.list_messages(group, limit=10) == []


async def test_solved_issue_needs_no_person_and_other_messages_stay_as_they_are(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    elsewhere = await saved_group(repository)
    flagged = MessageOutcome(label=MessageLabel.ISSUE, needs_person=True)
    issues = []
    for place, channel_message_id in ((group, "m1"), (group, "m2"), (elsewhere, "m1")):
        issue = await repository.save_message(
            place, incoming_message(channel_message_id=channel_message_id), gets_reply=True
        )
        await repository.save_outcome(issue, flagged)
        issues.append(issue)
    first, _, foreign = issues
    good_news = await repository.save_message(
        group, incoming_message("It works now", channel_message_id="m3"), gets_reply=True
    )

    await repository.save_outcome(
        good_news,
        MessageOutcome(
            label=MessageLabel.SOLVED,
            needs_person=False,
            solved_message_ids=(first.message_id, foreign.message_id),
        ),
    )

    saved = [
        *await repository.list_messages(group, limit=10),
        *await repository.list_messages(elsewhere, limit=10),
    ]
    assert [(message.is_solved, message.needs_person) for message in saved] == [
        (True, False),
        (False, True),
        (False, False),
        (False, True),
    ]


async def test_code_finding_is_saved_with_its_message_only(repository: MessageRepository) -> None:
    group = await saved_group(repository)
    unknown_problem = MessageOutcome(
        label=MessageLabel.ISSUE, needs_person=True, needs_code_check=True
    )
    for channel_message_id in ("m1", "m2"):
        issue = await repository.save_message(
            group, incoming_message(channel_message_id=channel_message_id), gets_reply=True
        )
        await repository.save_outcome(issue, unknown_problem)

    waiting = await repository.next_code_check()
    assert waiting is not None
    await repository.save_code_finding(waiting, "Free from 100 euros.")

    first, second = await repository.list_messages(group, limit=10)
    assert waiting.message_id == first.message_id
    assert (first.needs_code_check, first.code_finding) == (False, "Free from 100 euros.")
    assert (second.needs_code_check, second.code_finding) == (True, None)
    assert first.needs_person

    good_news = await repository.save_message(
        group, incoming_message("It works now", channel_message_id="m3"), gets_reply=True
    )
    await repository.save_outcome(
        good_news,
        MessageOutcome(
            label=MessageLabel.SOLVED, needs_person=False, solved_message_ids=(second.message_id,)
        ),
    )
    assert await repository.next_code_check() is None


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
            result = await process_next_message(
                repository, wiring.get_language_model(), FakeSource(), get_settings()
            )
    finally:
        await wiring.close_connections()

    issue, reply = await repository.list_messages(group, limit=10)
    assert issue.label is MessageLabel.ISSUE
    assert reply.reply_to_message_id == issue.message_id


async def answered_issue(repository: MessageRepository) -> Group:
    """A group with one issue whose reply is the only one waiting to be sent."""
    while (left_over := await repository.claim_next_reply()) is not None:
        await repository.mark_reply_failed(left_over)
    group = await saved_group(repository)
    message = await repository.save_message(group, incoming_message(), gets_reply=True)
    await repository.save_outcome(message, ISSUE_WITH_REPLY)
    return group


async def test_reply_is_claimed_once_and_marked_as_sent(repository: MessageRepository) -> None:
    group = await answered_issue(repository)

    reply = await repository.claim_next_reply()
    assert reply is not None
    assert (reply.channel_group_id, reply.recipient_id, reply.quoted_message_id) == (
        group.channel_group_id,
        "asha",
        "m1",
    )
    assert await repository.claim_next_reply() is None
    await repository.mark_reply_sent(reply, "wamid.reply")

    issue, sent = await repository.list_messages(group, limit=10)
    assert sent.delivery_status is DeliveryStatus.SENT
    assert not issue.needs_person


async def test_returned_reply_waits_again(repository: MessageRepository) -> None:
    group = await answered_issue(repository)
    reply = await repository.claim_next_reply()
    assert reply is not None

    assert await repository.return_reply(reply) == 1
    assert await repository.claim_next_reply() == reply
    await repository.mark_reply_failed(reply)

    issue, failed = await repository.list_messages(group, limit=10)
    assert failed.delivery_status is DeliveryStatus.FAILED
    assert issue.needs_person


async def test_interrupted_reply_is_flagged_and_not_sent_again(
    repository: MessageRepository,
) -> None:
    group = await answered_issue(repository)
    await repository.claim_next_reply()

    assert await repository.fail_interrupted_replies() == 1

    assert await repository.claim_next_reply() is None
    issue, _ = await repository.list_messages(group, limit=10)
    assert issue.needs_person


async def test_reply_that_never_arrived_is_flagged_in_its_own_group_only(
    repository: MessageRepository,
) -> None:
    group = await answered_issue(repository)
    other_group = await saved_group(repository)
    reply = await repository.claim_next_reply()
    assert reply is not None
    await repository.mark_reply_sent(reply, "wamid.lost")

    def lost_in(channel_group_id: str) -> FailedDelivery:
        return FailedDelivery(channel_group_id=channel_group_id, channel_message_id="wamid.lost")

    whatsapp = ChannelName.WHATSAPP
    assert not await repository.fail_sent_reply(whatsapp, lost_in(other_group.channel_group_id))
    assert not await repository.fail_sent_reply(whatsapp, lost_in("unknown"))
    assert await repository.fail_sent_reply(whatsapp, lost_in(group.channel_group_id))

    issue, failed = await repository.list_messages(group, limit=10)
    assert failed.delivery_status is DeliveryStatus.FAILED
    assert issue.needs_person


async def test_same_solution_is_remembered_for_its_sender_only(
    repository: MessageRepository,
) -> None:
    group = await saved_group(repository)
    outcome = ISSUE_WITH_REPLY.model_copy(update={"known_issue_id": "login-error-500"})
    first = await repository.save_message(group, incoming_message(), gets_reply=True)
    await repository.save_outcome(first, outcome)
    again = await repository.save_message(
        group, incoming_message(channel_message_id="m2"), gets_reply=True
    )
    from_meera = await repository.save_message(
        group, incoming_message(sender_id="meera", channel_message_id="m3"), gets_reply=True
    )

    assert await repository.has_answered_with(again, "login-error-500", within_days=7)
    assert not await repository.has_answered_with(again, "another-issue", within_days=7)
    assert not await repository.has_answered_with(from_meera, "login-error-500", within_days=7)
