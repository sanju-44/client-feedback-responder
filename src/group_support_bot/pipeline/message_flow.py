"""Takes the next waiting message through triage, lookup and reply."""

from collections.abc import Sequence
from enum import StrEnum

import structlog

from group_support_bot.domain.thread_rules import text_to_match, text_to_sort, text_with_image
from group_support_bot.modules.intake import api as intake
from group_support_bot.modules.lookup import api as lookup
from group_support_bot.modules.reply import api as reply
from group_support_bot.modules.triage import api as triage
from group_support_bot.modules.vision import api as vision
from group_support_bot.shared.contracts import (
    ChannelName,
    DeliveryStatus,
    KnownIssue,
    MessageLabel,
    MessageOutcome,
    StoredMessage,
)
from group_support_bot.shared.errors import RetryableError
from group_support_bot.shared.log_events import LogEvent
from group_support_bot.shared.ports import KnownIssueSource, LanguageModel, MessageStore
from group_support_bot.shared.settings import Settings


class FlowResult(StrEnum):
    NOTHING_WAITING = "nothing_waiting"
    FINISHED = "finished"
    FAILED = "failed"


async def process_next_message(
    store: MessageStore, model: LanguageModel, source: KnownIssueSource, settings: Settings
) -> FlowResult:
    """Sorts the oldest waiting message, and replies or closes the issues it answers if it should.
    One failure is one attempt.
    """
    message = await store.next_waiting_message()
    if message is None:
        return FlowResult.NOTHING_WAITING
    earlier = await intake.list_earlier_messages(message, store, settings.thread_max_messages)
    try:
        text = text_with_image(await _look_at_image(message, store, model))
        max_characters = settings.thread_message_max_characters
        label = await triage.sort_message(text_to_sort(text, earlier, max_characters), model)
    except RetryableError as error:
        await _record_failure(message, error, store, settings.sorting_max_attempts)
        return FlowResult.FAILED
    outcome = MessageOutcome(
        label=label, needs_person=False, solved_message_ids=_solved_issues(label, earlier)
    )
    if reply.is_reply_due(message, label):
        thread_text = text_to_match(text, earlier, max_characters)
        known_issue, needs_code_check = await _find_new_solution(
            message, text, thread_text, store, model, source, settings
        )
        outcome = MessageOutcome(
            label=label,
            needs_person=known_issue is None,
            reply_text=reply.write_reply(message, known_issue),
            reply_delivery=await _first_delivery_status(message, store),
            known_issue_id=None if known_issue is None else known_issue.known_issue_id,
            needs_code_check=needs_code_check,
        )
    await _finish(message, outcome, store)
    return FlowResult.FINISHED


async def _look_at_image(
    message: StoredMessage, store: MessageStore, model: LanguageModel
) -> StoredMessage:
    """The message with what its image shows. The model looks once: its words are kept."""
    if not message.has_image or message.image_description is not None:
        return message
    image = await intake.get_image(message.group_id, message.message_id, store)
    description = await vision.describe_image(image.content, model)
    await store.save_image_description(message, description)
    return message.model_copy(update={"image_description": description})


def _solved_issues(label: MessageLabel, earlier: Sequence[StoredMessage]) -> tuple[str, ...]:
    """The issues above a message that says that the problem is solved."""
    if label is not MessageLabel.SOLVED:
        return ()
    return tuple(above.message_id for above in earlier if above.label is MessageLabel.ISSUE)


async def _finish(message: StoredMessage, outcome: MessageOutcome, store: MessageStore) -> None:
    await store.save_outcome(message, outcome)
    structlog.get_logger().info(
        LogEvent.MESSAGE_SORTED,
        message_id=message.message_id,
        label=outcome.label,
        has_reply=outcome.reply_text is not None,
        known_issue_id=outcome.known_issue_id,
        solved_count=len(outcome.solved_message_ids),
    )


async def _find_new_solution(
    message: StoredMessage,
    text: str,
    thread_text: str,
    store: MessageStore,
    model: LanguageModel,
    source: KnownIssueSource,
    settings: Settings,
) -> tuple[KnownIssue | None, bool]:
    """A known issue whose solution this person has not just been given, and whether to look in the
    code because no known issue matches. No known issue means that a person has to look, which is
    also the answer when the lookup fails: the sender should not wait for it.
    """
    logger = structlog.get_logger()
    try:
        known_issue = await lookup.find_known_issue(
            message.tenant_id, text, thread_text, source, model
        )
    except RetryableError as error:
        logger.warning(
            LogEvent.LOOKUP_FAILED, message_id=message.message_id, reason_code=error.reason
        )
        return None, False
    if known_issue is None:
        return None, True
    if await store.has_answered_with(
        message, known_issue.known_issue_id, settings.repeated_solution_days
    ):
        logger.info(LogEvent.LOOKUP_REPEATED, message_id=message.message_id)
        return None, False
    return known_issue, False


async def _first_delivery_status(message: StoredMessage, store: MessageStore) -> DeliveryStatus:
    """In the simulated group a saved reply is already visible. Any other channel must send it."""
    group = await intake.get_group(message.group_id, store)
    if group.channel is ChannelName.SIMULATOR:
        return DeliveryStatus.SENT
    return DeliveryStatus.WAITING


async def _record_failure(
    message: StoredMessage, error: RetryableError, store: MessageStore, max_attempts: int
) -> None:
    """Counts the attempt. After the last one the message is flagged for a person."""
    attempts = await store.count_failed_attempt(message)
    is_last = attempts >= max_attempts
    if is_last:
        await store.save_outcome(message, MessageOutcome(label=None, needs_person=True))
    structlog.get_logger().warning(
        LogEvent.MESSAGE_SORT_FAILED,
        message_id=message.message_id,
        reason_code=error.reason,
        attempts=attempts,
        needs_person=is_last,
    )
