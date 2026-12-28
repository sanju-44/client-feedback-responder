"""Takes the next waiting message through triage and reply."""

from enum import StrEnum

import structlog

from group_support_bot.modules.intake import api as intake
from group_support_bot.modules.reply import api as reply
from group_support_bot.modules.triage import api as triage
from group_support_bot.shared.contracts import (
    ChannelName,
    DeliveryStatus,
    MessageOutcome,
    StoredMessage,
)
from group_support_bot.shared.errors import RetryableError
from group_support_bot.shared.log_events import LogEvent
from group_support_bot.shared.ports import LanguageModel, MessageStore


class FlowResult(StrEnum):
    NOTHING_WAITING = "nothing_waiting"
    FINISHED = "finished"
    FAILED = "failed"


async def process_next_message(
    store: MessageStore, model: LanguageModel, max_attempts: int
) -> FlowResult:
    """Sorts the oldest waiting message and replies if it should. One failure is one attempt."""
    message = await store.next_waiting_message()
    if message is None:
        return FlowResult.NOTHING_WAITING
    try:
        label = await triage.sort_message(message.text, model)
    except RetryableError as error:
        await _record_failure(message, error, store, max_attempts)
        return FlowResult.FAILED
    reply_text = reply.write_reply(message, label)
    has_reply = reply_text is not None
    await store.save_outcome(
        message,
        MessageOutcome(
            label=label,
            needs_person=has_reply,
            reply_text=reply_text,
            reply_delivery=await _first_delivery_status(message, store) if has_reply else None,
        ),
    )
    structlog.get_logger().info(
        LogEvent.MESSAGE_SORTED, message_id=message.message_id, label=label, has_reply=has_reply
    )
    return FlowResult.FINISHED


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
