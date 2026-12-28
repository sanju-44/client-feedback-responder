"""Data shapes passed between modules. Modules agree on these, never on each other's code.

Pydantic v2 models with `frozen=True`. Adding an optional field is allowed. Renaming or removing
a field another module reads is not. Each contract is added with the first module that needs it.
"""

from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict


class MessageLabel(StrEnum):
    """What triage decides a message is."""

    ISSUE = "issue"
    SUGGESTION = "suggestion"
    OTHER = "other"


class MessageStatus(StrEnum):
    WAITING = "waiting"
    DONE = "done"


class _Contract(BaseModel):
    model_config = ConfigDict(frozen=True)


class GroupMember(_Contract):
    """A known person in a group. The bot replies only to members with `gets_reply`."""

    member_id: str
    name: str
    gets_reply: bool


class Group(_Contract):
    """One group chat. It belongs to exactly one client (tenant)."""

    group_id: str
    tenant_id: str
    name: str
    members: tuple[GroupMember, ...]


class IncomingMessage(_Contract):
    """A message as any chat channel hands it over. Text only for now; images come later."""

    channel_message_id: str
    sender_id: str
    sender_name: str
    text: str
    sent_at: AwareDatetime


class StoredMessage(_Contract):
    """A saved message, the bot's own replies included."""

    message_id: str
    tenant_id: str
    group_id: str
    sender_id: str
    sender_name: str
    text: str
    sent_at: AwareDatetime
    is_from_bot: bool
    gets_reply: bool
    status: MessageStatus
    label: MessageLabel | None
    needs_person: bool
    reply_to_message_id: str | None


class MessageOutcome(_Contract):
    """How a message ended. No label means the model could not sort it."""

    label: MessageLabel | None
    needs_person: bool
    reply_text: str | None = None
