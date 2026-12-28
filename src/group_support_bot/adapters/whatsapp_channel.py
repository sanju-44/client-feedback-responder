"""WhatsApp's Cloud API: reads what Meta sends to the webhook, and sends replies."""

import hashlib
import hmac
from datetime import UTC, datetime
from typing import Any

import httpx
import structlog
from pydantic import BaseModel, Field, ValidationError

from group_support_bot.shared.contracts import (
    ChannelUpdate,
    FailedDelivery,
    IncomingMessage,
    OutgoingReply,
    ReceivedMessage,
)
from group_support_bot.shared.errors import NeedsReviewError, ReasonCode, RetryableError
from group_support_bot.shared.log_events import LogEvent, scrub_error

_SIGNATURE_PREFIX = "sha256="
_UNKNOWN_NAME = "Unknown person"
# Meta says "wait" or "try again later" for these: rate limits, and servers that are down.
# Any other code means that sending the same reply again would not help, or could post it twice.
_RETRY_ERROR_CODES = {2, 4, 80007, 130429, 131016, 131056, 133004}


class _Profile(BaseModel):
    name: str = _UNKNOWN_NAME


class _Contact(BaseModel):
    profile: _Profile = _Profile()
    wa_id: str | None = None
    user_id: str | None = None


class _Text(BaseModel):
    body: str


class _TextMessage(BaseModel):
    """`from` is missing when WhatsApp hides the phone number. Then `from_user_id` identifies."""

    id: str
    timestamp: int
    text: _Text
    phone_number: str | None = Field(default=None, alias="from")
    from_user_id: str | None = None


class _Metadata(BaseModel):
    phone_number_id: str


class _Value(BaseModel):
    metadata: _Metadata
    contacts: list[_Contact] = []
    messages: list[dict[str, Any]] = []
    statuses: list[dict[str, Any]] = []


class _Change(BaseModel):
    field: str
    value: dict[str, Any]


class _Entry(BaseModel):
    changes: list[_Change] = []


class _Notification(BaseModel):
    entry: list[_Entry] = []


class WhatsAppWebhook:
    """The receiving side. Only Meta and we know the app secret, so it proves the sender."""

    def __init__(self, app_secret: str, verify_token: str) -> None:
        self._app_secret = app_secret.encode()
        self._verify_token = verify_token.encode()

    def is_verify_token(self, token: str) -> bool:
        """Whether this is the token entered in Meta's app dashboard."""
        return hmac.compare_digest(token.encode(), self._verify_token)

    def is_signed(self, body: bytes, signature: str) -> bool:
        """Whether Meta signed exactly these bytes."""
        expected = hmac.new(self._app_secret, body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature.encode(), f"{_SIGNATURE_PREFIX}{expected}".encode())

    def read(self, body: bytes) -> ChannelUpdate:
        """The text messages and failed deliveries in a notification.

        Whatever cannot be read is logged and left out: refusing it would make Meta send the whole
        notification again for days.
        """
        messages: list[ReceivedMessage] = []
        failures: list[FailedDelivery] = []
        try:
            notification = _Notification.model_validate_json(body)
        except ValidationError as error:
            _log_unreadable(error)
            return ChannelUpdate(messages=(), failed_deliveries=())
        for change in (change for entry in notification.entry for change in entry.changes):
            if change.field != "messages":
                continue
            try:
                value = _Value.model_validate(change.value)
            except ValidationError as error:
                _log_unreadable(error)
                continue
            messages += _received_messages(value)
            failures += [
                FailedDelivery(
                    channel_group_id=value.metadata.phone_number_id,
                    channel_message_id=str(status.get("id")),
                )
                for status in value.statuses
                if status.get("status") == "failed"
            ]
        return ChannelUpdate(messages=tuple(messages), failed_deliveries=tuple(failures))


class WhatsAppChannel:
    """The sending side: a ChatChannel for one-to-one chats."""

    def __init__(self, client: httpx.AsyncClient, api_url: str, access_token: str) -> None:
        self._client = client
        self._api_url = api_url
        self._headers = {"Authorization": f"Bearer {access_token}"}

    async def send_reply(self, reply: OutgoingReply) -> str:
        """Sends the reply, quoting the message it answers. Returns WhatsApp's message ID.

        Raises RetryableError only when the reply was certainly not sent.
        """
        is_phone_number = reply.recipient_id.isdigit()
        request = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to" if is_phone_number else "recipient": reply.recipient_id,
            "context": {"message_id": reply.quoted_message_id},
            "type": "text",
            "text": {"preview_url": False, "body": reply.text},
        }
        try:
            response = await self._client.post(
                f"{self._api_url}/{reply.channel_group_id}/messages",
                headers=self._headers,
                json=request,
            )
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as error:
            raise RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE, type(error).__name__) from error
        except httpx.HTTPError as error:  # it may have arrived before the connection broke
            raise NeedsReviewError(ReasonCode.REPLY_UNCONFIRMED, type(error).__name__) from error
        if response.is_success:
            return _sent_message_id(response)
        raise _refusal(response)


def _received_messages(value: _Value) -> list[ReceivedMessage]:
    name_by_id = {
        person_id: contact.profile.name
        for contact in value.contacts
        for person_id in (contact.wa_id, contact.user_id)
        if person_id
    }
    received = []
    for raw_message in value.messages:
        if raw_message.get("type") != "text":
            structlog.get_logger().info(
                LogEvent.MESSAGE_IGNORED, message_type=str(raw_message.get("type"))
            )
            continue
        try:
            message = _TextMessage.model_validate(raw_message)
        except ValidationError as error:
            _log_unreadable(error)
            continue
        sender_id = message.phone_number or message.from_user_id
        if sender_id is None:
            structlog.get_logger().info(LogEvent.MESSAGE_IGNORED, message_type="no sender")
            continue
        received.append(
            ReceivedMessage(
                channel_group_id=value.metadata.phone_number_id,
                message=IncomingMessage(
                    channel_message_id=message.id,
                    sender_id=sender_id,
                    sender_name=name_by_id.get(sender_id, _UNKNOWN_NAME),
                    text=message.text.body,
                    sent_at=datetime.fromtimestamp(message.timestamp, UTC),
                ),
            )
        )
    return received


def _log_unreadable(error: ValidationError) -> None:
    structlog.get_logger().warning(LogEvent.WEBHOOK_UNREADABLE, error_type=scrub_error(error))


def _sent_message_id(response: httpx.Response) -> str:
    try:
        return str(response.json()["messages"][0]["id"])
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise NeedsReviewError(ReasonCode.REPLY_UNCONFIRMED, type(error).__name__) from error


def _refusal(response: httpx.Response) -> RetryableError | NeedsReviewError:
    """What a refused reply means. Meta's error code goes to the log: it says what to fix."""
    try:
        error_code = int(response.json()["error"]["code"])
    except ValueError, KeyError, TypeError:
        return NeedsReviewError(ReasonCode.REPLY_UNCONFIRMED)
    structlog.get_logger().warning(
        LogEvent.WHATSAPP_REFUSED, status=response.status_code, whatsapp_error_code=error_code
    )
    if error_code in _RETRY_ERROR_CODES:
        return RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE)
    return NeedsReviewError(ReasonCode.REPLY_REFUSED)
