"""Handles what a chat channel reports: new messages, and replies it could not deliver."""

import structlog

from group_support_bot.modules.intake import api as intake
from group_support_bot.shared.contracts import ChannelName, ChannelUpdate
from group_support_bot.shared.errors import RequestRejectedError
from group_support_bot.shared.log_events import LogEvent
from group_support_bot.shared.ports import MessageStore
from group_support_bot.shared.settings import Settings


async def process_channel_update(
    channel: ChannelName, update: ChannelUpdate, store: MessageStore, settings: Settings
) -> None:
    """Saves the messages and flags the failed replies. A refused message is only logged, because
    the channel would send it again and again otherwise.
    """
    for received in update.messages:
        try:
            await intake.accept_message(
                channel,
                received.channel_group_id,
                received.message,
                store,
                settings.message_max_characters,
                settings.image_max_bytes,
            )
        except RequestRejectedError as error:
            structlog.get_logger().warning(LogEvent.MESSAGE_REFUSED, reason_code=error.reason)
    for failure in update.failed_deliveries:
        is_known = await store.fail_sent_reply(channel, failure)
        structlog.get_logger().warning(LogEvent.REPLY_UNDELIVERED, is_known=is_known)
