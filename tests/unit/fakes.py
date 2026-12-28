"""Small stand-ins for the ports, and made-up chat data."""

from collections.abc import Sequence
from datetime import UTC, datetime

from group_support_bot.shared.contracts import (
    Group,
    GroupMember,
    IncomingMessage,
    MessageOutcome,
    MessageStatus,
    StoredMessage,
)
from group_support_bot.shared.errors import RetryableError

SENT_AT = datetime(2027, 1, 4, 9, 30, tzinfo=UTC)
GROUP = Group(
    group_id="grp_test",
    tenant_id="ten_test",
    name="Test group",
    members=(
        GroupMember(member_id="asha", name="Asha", gets_reply=True),
        GroupMember(member_id="meera", name="Meera", gets_reply=False),
    ),
)


def incoming_message(
    text: str = "The login page is broken", sender_id: str = "asha", channel_message_id: str = "m1"
) -> IncomingMessage:
    return IncomingMessage(
        channel_message_id=channel_message_id,
        sender_id=sender_id,
        sender_name=sender_id.title(),
        text=text,
        sent_at=SENT_AT,
    )


class FakeModel:
    """Answers with a fixed label, or raises a fixed error."""

    def __init__(self, answer: str | RetryableError) -> None:
        self._answer = answer
        self.texts: list[str] = []

    async def choose(self, instructions: str, text: str, options: Sequence[str]) -> str:
        self.texts.append(text)
        if isinstance(self._answer, RetryableError):
            raise self._answer
        return self._answer


class FakeStore:
    """Keeps messages in a list, and outcomes by message ID."""

    def __init__(self) -> None:
        self.messages: list[StoredMessage] = []
        self.outcomes: dict[str, MessageOutcome] = {}
        self.failed_attempts = 0

    async def find_group(self, group_id: str) -> Group | None:
        return GROUP if group_id == GROUP.group_id else None

    async def save_message(
        self, group: Group, message: IncomingMessage, gets_reply: bool
    ) -> StoredMessage:
        stored = StoredMessage(
            message_id=f"msg_{message.channel_message_id}",
            tenant_id=group.tenant_id,
            group_id=group.group_id,
            sender_id=message.sender_id,
            sender_name=message.sender_name,
            text=message.text,
            sent_at=message.sent_at,
            is_from_bot=False,
            gets_reply=gets_reply,
            status=MessageStatus.WAITING,
            label=None,
            needs_person=False,
            reply_to_message_id=None,
        )
        self.messages.append(stored)
        return stored

    async def list_messages(self, group: Group, limit: int) -> list[StoredMessage]:
        return self.messages[-limit:]

    async def next_waiting_message(self) -> StoredMessage | None:
        waiting = [message for message in self.messages if message.message_id not in self.outcomes]
        return waiting[0] if waiting else None

    async def count_failed_attempt(self, message: StoredMessage) -> int:
        self.failed_attempts += 1
        return self.failed_attempts

    async def save_outcome(self, message: StoredMessage, outcome: MessageOutcome) -> None:
        self.outcomes[message.message_id] = outcome
