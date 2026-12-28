"""Decides whether a message gets a reply, and writes it."""

from group_support_bot.domain.reply_texts import NOTED_REPLY, SOLUTION_REPLY
from group_support_bot.shared.contracts import KnownIssue, MessageLabel, StoredMessage


def is_reply_due(message: StoredMessage, label: MessageLabel) -> bool:
    """Only an issue from a member the bot replies to gets a reply."""
    return label is MessageLabel.ISSUE and message.gets_reply


def write_reply(message: StoredMessage, known_issue: KnownIssue | None) -> str:
    """The stored solution, word for word, or that a person will look when there is none."""
    if known_issue is None:
        return NOTED_REPLY.format(sender_name=message.sender_name)
    return SOLUTION_REPLY.format(sender_name=message.sender_name, solution=known_issue.solution)
