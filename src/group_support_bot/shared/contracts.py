"""Data shapes passed between modules. Modules agree on these, never on each other's code.

Pydantic v2 models with `frozen=True`. Adding an optional field is allowed. Renaming or removing
a field another module reads is not. Each contract is added with the first module that needs it.
"""

from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict


class ChannelName(StrEnum):
    """Where a group's messages come from."""

    SIMULATOR = "simulator"
    WHATSAPP = "whatsapp"


class MessageLabel(StrEnum):
    """What triage decides a message is."""

    ISSUE = "issue"
    SOLVED = "solved"
    SUGGESTION = "suggestion"
    OTHER = "other"


class MessageStatus(StrEnum):
    WAITING = "waiting"
    DONE = "done"


class DeliveryStatus(StrEnum):
    """What became of a reply. `failed` includes replies that may or may not have arrived."""

    WAITING = "waiting"
    SENDING = "sending"
    SENT = "sent"
    FAILED = "failed"


class ImageType(StrEnum):
    """The kinds of image a message may have."""

    JPEG = "image/jpeg"
    PNG = "image/png"


class _Contract(BaseModel):
    model_config = ConfigDict(frozen=True)


class GroupMember(_Contract):
    """A known person in a group. The bot replies only to members with `gets_reply`."""

    member_id: str
    name: str
    gets_reply: bool


class Group(_Contract):
    """One group chat. It belongs to exactly one client (tenant).

    `channel_group_id` is the name its channel knows it by. For one-to-one WhatsApp chats that is
    the ID of our phone number: everyone who writes to it is a member of the same group here.
    """

    group_id: str
    tenant_id: str
    channel: ChannelName
    channel_group_id: str
    name: str
    members: tuple[GroupMember, ...]


class IncomingMessage(_Contract):
    """A message as any chat channel hands it over. With an image, the text is its caption and may
    be empty. `reply_to_message_id` is our own ID of the message that this one answers.
    """

    channel_message_id: str
    sender_id: str
    sender_name: str
    text: str
    sent_at: AwareDatetime
    reply_to_message_id: str | None = None
    image: bytes | None = None


class Image(_Contract):
    image_type: ImageType
    content: bytes


class StoredMessage(_Contract):
    """A saved message, the bot's own replies included. Its image is read on its own, and
    `image_description` tells what it shows once the model has looked at it. An issue `is_solved`
    when somebody who answered it said so. `code_finding` tells our team, never the group, whether
    the client's code explains an issue.
    """

    message_id: str
    tenant_id: str
    group_id: str
    sender_id: str
    sender_name: str
    text: str
    has_image: bool
    image_description: str | None = None
    sent_at: AwareDatetime
    is_from_bot: bool
    gets_reply: bool
    status: MessageStatus
    label: MessageLabel | None
    needs_person: bool
    is_solved: bool = False
    needs_code_check: bool = False
    code_finding: str | None = None
    reply_to_message_id: str | None
    delivery_status: DeliveryStatus | None


class KnownIssue(_Contract):
    """A problem of one client that has a solution. The solution is sent word for word."""

    known_issue_id: str
    problem: str
    solution: str


class CodeFile(_Contract):
    """A file of a client's program that a search found: in one line what it is for, and its line
    that matches the search best.
    """

    file_name: str
    summary: str
    matching_line: str


class MessageOutcome(_Contract):
    """How a message ended. No label means that the model could not sort it. `needs_code_check` is
    for an issue that no known issue matches. `solved_message_ids` are the issues that this message
    says are solved.
    """

    label: MessageLabel | None
    needs_person: bool
    reply_text: str | None = None
    reply_delivery: DeliveryStatus | None = None
    known_issue_id: str | None = None
    needs_code_check: bool = False
    solved_message_ids: tuple[str, ...] = ()


class OutgoingReply(_Contract):
    """A reply that a chat channel has to deliver."""

    message_id: str
    tenant_id: str
    channel_group_id: str
    recipient_id: str
    quoted_message_id: str
    text: str


class ReceivedMessage(_Contract):
    channel_group_id: str
    message: IncomingMessage


class FailedDelivery(_Contract):
    """A reply that the channel accepted first and then could not deliver."""

    channel_group_id: str
    channel_message_id: str


class ChannelUpdate(_Contract):
    """What a chat channel reports in one call."""

    messages: tuple[ReceivedMessage, ...]
    failed_deliveries: tuple[FailedDelivery, ...]
