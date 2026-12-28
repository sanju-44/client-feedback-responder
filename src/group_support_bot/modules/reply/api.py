"""Decides whether a message gets a reply, and writes it."""

from group_support_bot.domain.reply_texts import NOTED_REPLY
from group_support_bot.shared.contracts import MessageLabel, StoredMessage


def write_reply(message: StoredMessage, label: MessageLabel) -> str | None:
    """The reply to an issue from a member the bot replies to; None for every other message.

    There are no data tools yet, so the reply says that a person will look.
    """
    if label is not MessageLabel.ISSUE or not message.gets_reply:
        return None
    return NOTED_REPLY.format(sender_name=message.sender_name)
