"""Sends waiting replies through their chat channel, and records what became of them."""

import structlog

from group_support_bot.pipeline.message_flow import FlowResult
from group_support_bot.shared.contracts import OutgoingReply
from group_support_bot.shared.errors import NeedsReviewError, RetryableError, StageError
from group_support_bot.shared.log_events import LogEvent
from group_support_bot.shared.ports import ChatChannel, MessageStore


async def deliver_next_reply(
    store: MessageStore, channel: ChatChannel, max_attempts: int
) -> FlowResult:
    """Sends the oldest waiting reply. It is never sent twice: when it is not certain whether a
    reply went out, a person is told instead.
    """
    interrupted_count = await store.fail_interrupted_replies()
    if interrupted_count:
        structlog.get_logger().warning(LogEvent.REPLY_INTERRUPTED, count=interrupted_count)
    reply = await store.claim_next_reply()
    if reply is None:
        return FlowResult.NOTHING_WAITING
    try:
        channel_message_id = await channel.send_reply(reply)
    except RetryableError as error:
        if await store.return_reply(reply) >= max_attempts:
            await _give_up(reply, error, store)
        return FlowResult.FAILED
    except NeedsReviewError as error:
        await _give_up(reply, error, store)
        return FlowResult.FINISHED
    await store.mark_reply_sent(reply, channel_message_id)
    structlog.get_logger().info(LogEvent.REPLY_SENT, message_id=reply.message_id)
    return FlowResult.FINISHED


async def _give_up(reply: OutgoingReply, error: StageError, store: MessageStore) -> None:
    await store.mark_reply_failed(reply)
    structlog.get_logger().warning(
        LogEvent.REPLY_FAILED, message_id=reply.message_id, reason_code=error.reason
    )
