"""Small stand-ins for the ports, and made-up chat data."""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

from group_support_bot.shared.contracts import (
    ChannelName,
    FailedDelivery,
    Group,
    GroupMember,
    IncomingMessage,
    KnownIssue,
    MessageOutcome,
    MessageStatus,
    OutgoingReply,
    StoredMessage,
)
from group_support_bot.shared.errors import RetryableError

PNG_IMAGE = b"\x89PNG\r\n\x1a\nmade up"
JPEG_IMAGE = b"\xff\xd8\xffmade up"
SENT_AT = datetime(2027, 1, 4, 9, 30, tzinfo=UTC)
GROUP = Group(
    group_id="grp_test",
    tenant_id="ten_test",
    channel=ChannelName.SIMULATOR,
    channel_group_id="grp_test",
    name="Test group",
    members=(
        GroupMember(member_id="asha", name="Asha", gets_reply=True),
        GroupMember(member_id="meera", name="Meera", gets_reply=False),
    ),
)


def incoming_message(
    text: str = "The login page is broken",
    sender_id: str = "asha",
    channel_message_id: str = "m1",
    reply_to_message_id: str | None = None,
    image: bytes | None = None,
) -> IncomingMessage:
    return IncomingMessage(
        channel_message_id=channel_message_id,
        sender_id=sender_id,
        sender_name=sender_id.title(),
        text=text,
        sent_at=SENT_AT,
        reply_to_message_id=reply_to_message_id,
        image=image,
    )


def stored_message(
    text: str = "The login page is broken",
    message: IncomingMessage | None = None,
    group: Group = GROUP,
    gets_reply: bool = True,
) -> StoredMessage:
    """What is saved for a message, still waiting to be sorted."""
    message = message or incoming_message(text)
    return StoredMessage(
        message_id=f"msg_{message.channel_message_id}",
        tenant_id=group.tenant_id,
        group_id=group.group_id,
        sender_id=message.sender_id,
        sender_name=message.sender_name,
        text=message.text,
        has_image=message.image is not None,
        sent_at=message.sent_at,
        is_from_bot=False,
        gets_reply=gets_reply,
        status=MessageStatus.WAITING,
        label=None,
        needs_person=False,
        reply_to_message_id=message.reply_to_message_id,
        delivery_status=None,
    )


LOGIN_ISSUE = KnownIssue(
    known_issue_id="login-error-500",
    problem="The login page shows error 500",
    solution="Please clear the cookies.",
)


class FakeModel:
    """Gives fixed answers in order, and repeats the last one. An error is raised instead."""

    def __init__(
        self,
        *answers: str | RetryableError,
        description: str | RetryableError = "A made-up page",
        written: Sequence[str | RetryableError] = ("Delivery is free from 100 euros.",),
    ) -> None:
        self._answers = list(answers)
        self._description = description
        self._written = list(written)
        self.texts: list[str] = []
        self.writing_texts: list[str] = []
        self.images: list[bytes] = []

    async def choose(self, instructions: str, text: str, options: Sequence[str]) -> str:
        self.texts.append(text)
        return self._next(self._answers)

    async def describe(self, instructions: str, image: bytes) -> str:
        self.images.append(image)
        if isinstance(self._description, RetryableError):
            raise self._description
        return self._description

    async def write(self, instructions: str, text: str, max_tokens: int) -> str:
        self.writing_texts.append(text)
        return self._next(self._written)

    def _next(self, answers: list[str | RetryableError]) -> str:
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, RetryableError):
            raise answer
        return answer


class FakeSource:
    """Knows a fixed list of issues, or raises a fixed error."""

    def __init__(
        self, known_issues: Sequence[KnownIssue] = (), error: RetryableError | None = None
    ) -> None:
        self._known_issues = list(known_issues)
        self._error = error
        self.tenant_ids: list[str] = []

    async def find_known_issues(self, tenant_id: str, text: str) -> list[KnownIssue]:
        self.tenant_ids.append(tenant_id)
        if self._error is not None:
            raise self._error
        return self._known_issues


class FakeCode:
    """The made-up program of one client, or a fixed error. Nobody else has code."""

    def __init__(
        self, code_by_name: Mapping[str, str], error: RetryableError | None = None
    ) -> None:
        self._code_by_name = code_by_name
        self._error = error
        self.opened: list[str] = []
        self.asked_words: list[str] = []
        self.asked_characters: set[int] = set()

    async def find_code_files(self, tenant_id: str, words: str, max_files: int) -> list[str] | None:
        """The first files, whatever the words are."""
        self.asked_words.append(words)
        if self._error is not None:
            raise self._error
        if tenant_id != "ten_test":
            return None
        return list(self._code_by_name)[:max_files]

    async def read_code_file(
        self, tenant_id: str, file_name: str, words: str, max_characters: int
    ) -> str:
        assert tenant_id == "ten_test"
        self.opened.append(file_name)
        self.asked_words.append(words)
        self.asked_characters.add(max_characters)
        return self._code_by_name[file_name]


class FakeStore:
    """Keeps messages in a list, and outcomes by message ID. Replies are given by the test."""

    def __init__(self, group: Group = GROUP, waiting_replies: Sequence[OutgoingReply] = ()) -> None:
        self._group = group
        self.waiting_replies = list(waiting_replies)
        self.sent_ids: list[str] = []
        self.failed_replies: list[OutgoingReply] = []
        self.interrupted_count = 0
        self.failed_deliveries: list[FailedDelivery] = []
        self.messages: list[StoredMessage] = []
        self.images: dict[str, bytes] = {}
        self.outcomes: dict[str, MessageOutcome] = {}
        self.failed_attempts = 0

    async def find_group(self, group_id: str) -> Group | None:
        return self._group if group_id == self._group.group_id else None

    async def find_channel_group(self, channel: ChannelName, channel_group_id: str) -> Group | None:
        known = (self._group.channel, self._group.channel_group_id)
        return self._group if (channel, channel_group_id) == known else None

    async def save_message(
        self, group: Group, message: IncomingMessage, gets_reply: bool
    ) -> StoredMessage:
        stored = stored_message(message=message, group=group, gets_reply=gets_reply)
        self.messages.append(stored)
        if message.image is not None:
            self.images[stored.message_id] = message.image
        return stored

    async def list_messages(self, group: Group, limit: int) -> list[StoredMessage]:
        return self.messages[-limit:]

    async def delete_messages(self, group: Group) -> int:
        deleted_count = len(self.messages)
        self.messages, self.images = [], {}
        return deleted_count

    async def find_message(
        self, tenant_id: str, group_id: str, message_id: str
    ) -> StoredMessage | None:
        key = (tenant_id, group_id, message_id)
        return next(
            (m for m in self.messages if (m.tenant_id, m.group_id, m.message_id) == key), None
        )

    async def find_image(self, tenant_id: str, group_id: str, message_id: str) -> bytes | None:
        return self.images.get(message_id)

    async def save_image_description(self, message: StoredMessage, description: str) -> None:
        described = message.model_copy(update={"image_description": description})
        self.messages[self.messages.index(message)] = described

    async def next_waiting_message(self) -> StoredMessage | None:
        waiting = [message for message in self.messages if message.message_id not in self.outcomes]
        return waiting[0] if waiting else None

    async def count_failed_attempt(self, message: StoredMessage) -> int:
        self.failed_attempts += 1
        return self.failed_attempts

    async def save_outcome(self, message: StoredMessage, outcome: MessageOutcome) -> None:
        self.outcomes[message.message_id] = outcome
        self.messages = [
            saved.model_copy(
                update={"label": outcome.label, "needs_code_check": outcome.needs_code_check}
            )
            if saved.message_id == message.message_id
            else saved
            for saved in self.messages
        ]

    async def has_answered_with(
        self, message: StoredMessage, known_issue_id: str, within_days: int
    ) -> bool:
        return any(outcome.known_issue_id == known_issue_id for outcome in self.outcomes.values())

    async def next_code_check(self) -> StoredMessage | None:
        return next((message for message in self.messages if message.needs_code_check), None)

    async def save_code_finding(self, message: StoredMessage, finding: str | None) -> None:
        checked = message.model_copy(update={"needs_code_check": False, "code_finding": finding})
        self.messages[self.messages.index(message)] = checked

    async def claim_next_reply(self) -> OutgoingReply | None:
        return self.waiting_replies.pop(0) if self.waiting_replies else None

    async def return_reply(self, reply: OutgoingReply) -> int:
        self.waiting_replies.insert(0, reply)
        self.failed_attempts += 1
        return self.failed_attempts

    async def mark_reply_sent(self, reply: OutgoingReply, channel_message_id: str) -> None:
        self.sent_ids.append(channel_message_id)

    async def mark_reply_failed(self, reply: OutgoingReply) -> None:
        self.failed_replies.append(reply)
        self.waiting_replies = [waiting for waiting in self.waiting_replies if waiting != reply]

    async def fail_interrupted_replies(self) -> int:
        return self.interrupted_count

    async def fail_sent_reply(self, channel: ChannelName, failure: FailedDelivery) -> bool:
        self.failed_deliveries.append(failure)
        return True
