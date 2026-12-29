"""Request and response shapes of the public API. Versioned with /v1: change them with care."""

from typing import Annotated

from pydantic import AwareDatetime, Base64Bytes, BaseModel, Field, StringConstraints

from group_support_bot.shared.contracts import (
    ChannelName,
    DeliveryStatus,
    MessageLabel,
    MessageStatus,
)
from group_support_bot.shared.errors import ReasonCode

ShortText = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class HealthResponse(BaseModel):
    status: str


class ReadinessResponse(BaseModel):
    status: str
    checks: dict[str, bool]


class ErrorResponse(BaseModel):
    """What a refused or failed request returns. `error_id` is set only for an unexpected error."""

    request_id: str
    reason_code: ReasonCode
    error_id: str | None = None


class SendMessageRequest(BaseModel):
    """A message for a group. Sending the same `message_id` again changes nothing.

    With an image, a JPEG or PNG file in Base64, the text is its caption and may be left out.
    """

    message_id: ShortText
    sender_id: ShortText
    sender_name: ShortText
    text: str = ""
    sent_at: AwareDatetime
    reply_to_message_id: ShortText | None = None
    image: Base64Bytes | None = Field(default=None, repr=False)


class SavedMessageResponse(BaseModel):
    message_id: str
    status: MessageStatus


class MemberResponse(BaseModel):
    member_id: str
    name: str
    gets_reply: bool


class GroupResponse(BaseModel):
    group_id: str
    channel: ChannelName
    name: str
    members: list[MemberResponse]


class MessageResponse(BaseModel):
    """`label` is empty while a message waits, for the bot's replies, and when sorting failed.
    `is_solved` is for an issue: somebody who answered it said that it is solved. `code_finding` is
    for our team only: whether the client's code explains an issue, in the model's words.
    """

    message_id: str
    sender_id: str
    sender_name: str
    text: str
    has_image: bool
    sent_at: AwareDatetime
    is_from_bot: bool
    status: MessageStatus
    label: MessageLabel | None
    needs_person: bool
    is_solved: bool
    needs_code_check: bool
    code_finding: str | None
    reply_to_message_id: str | None
    delivery_status: DeliveryStatus | None


class MessageListResponse(BaseModel):
    messages: list[MessageResponse]


class DeletedMessagesResponse(BaseModel):
    deleted_count: int
