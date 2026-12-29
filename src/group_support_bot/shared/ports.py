"""Interfaces to outside services, as typing.Protocol classes.

A port exists only where a swap is realistic (storage, a model, another company's API), is named
by its role and never by a tool, and is added together with its first adapter.
"""

from collections.abc import Sequence
from typing import Protocol

from group_support_bot.shared.contracts import (
    ChannelName,
    ChannelUpdate,
    FailedDelivery,
    Group,
    IncomingMessage,
    KnownIssue,
    MessageOutcome,
    OutgoingReply,
    StoredMessage,
)


class ChatChannel(Protocol):
    async def send_reply(self, reply: OutgoingReply) -> str:
        """Sends a reply and returns the channel's ID for it.

        Raises RetryableError only when it was certainly not sent, and NeedsReviewError otherwise.
        """
        ...


class ChannelWebhook(Protocol):
    def is_verify_token(self, token: str) -> bool: ...

    def is_signed(self, body: bytes, signature: str) -> bool: ...

    def read(self, body: bytes) -> ChannelUpdate: ...


class LanguageModel(Protocol):
    async def choose(self, instructions: str, text: str, options: Sequence[str]) -> str:
        """The one option that fits the text. Raises RetryableError when there is no answer."""
        ...

    async def describe(self, instructions: str, image: bytes) -> str:
        """What the image shows. Raises RetryableError when there is no answer."""
        ...

    async def write(self, instructions: str, text: str, max_tokens: int) -> str:
        """A few words or sentences about the text. Raises RetryableError when there is no answer.
        They are for our own code and our team, never for a client.
        """
        ...


class KnownIssueSource(Protocol):
    async def find_known_issues(self, tenant_id: str, text: str) -> list[KnownIssue]:
        """Known issues of this client that may match the text, the likeliest first."""
        ...


class CodeSource(Protocol):
    async def find_code_files(self, tenant_id: str, words: str, max_files: int) -> list[str] | None:
        """The names of files of this client's program that may be about these words, the likeliest
        first. None when we have no code of this client.
        """
        ...

    async def read_code_file(
        self, tenant_id: str, file_name: str, words: str, max_characters: int
    ) -> str:
        """The code of one file that was found, or of a longer one its methods that are about these
        words.
        """
        ...


class MessageStore(Protocol):
    async def find_group(self, group_id: str) -> Group | None: ...

    async def find_channel_group(
        self, channel: ChannelName, channel_group_id: str
    ) -> Group | None: ...

    async def save_message(
        self, group: Group, message: IncomingMessage, gets_reply: bool
    ) -> StoredMessage:
        """Saves a message once. A repeat returns the message saved the first time."""
        ...

    async def list_messages(self, group: Group, limit: int) -> list[StoredMessage]:
        """The group's newest messages, oldest first."""
        ...

    async def delete_messages(self, group: Group) -> int:
        """Deletes the group's messages, replies and images for good. Returns how many messages."""
        ...

    async def find_message(
        self, tenant_id: str, group_id: str, message_id: str
    ) -> StoredMessage | None:
        """One message of this group."""
        ...

    async def find_image(self, tenant_id: str, group_id: str, message_id: str) -> bytes | None:
        """The image of one message of this group."""
        ...

    async def save_image_description(self, message: StoredMessage, description: str) -> None:
        """Keeps what the image shows, for another attempt and for the replies to this message."""
        ...

    async def next_waiting_message(self) -> StoredMessage | None:
        """The oldest unsorted message of any client."""
        ...

    async def count_failed_attempt(self, message: StoredMessage) -> int:
        """Adds one failed attempt and returns how many there are."""
        ...

    async def save_outcome(self, message: StoredMessage, outcome: MessageOutcome) -> None:
        """Finishes a message, posts its reply and closes the issues it solves, together. Does
        nothing if already finished.
        """
        ...

    async def has_answered_with(
        self, message: StoredMessage, known_issue_id: str, within_days: int
    ) -> bool:
        """Whether this sender got the same solution in this group before."""
        ...

    async def next_code_check(self) -> StoredMessage | None:
        """The oldest issue of any client that still has to be looked up in the code."""
        ...

    async def save_code_finding(self, message: StoredMessage, finding: str | None) -> None:
        """Ends the code check of a message. None when there is nothing to tell."""
        ...

    async def claim_next_reply(self) -> OutgoingReply | None:
        """The oldest waiting reply of any client, now marked as being sent."""
        ...

    async def return_reply(self, reply: OutgoingReply) -> int:
        """Lets a reply that was not sent wait again. Returns how often that has happened."""
        ...

    async def mark_reply_sent(self, reply: OutgoingReply, channel_message_id: str) -> None: ...

    async def mark_reply_failed(self, reply: OutgoingReply) -> None:
        """Gives a reply up and flags the message it answers for a person."""
        ...

    async def fail_interrupted_replies(self) -> int:
        """Gives up replies whose sending was cut off, as they may have arrived. Returns how many.

        Only the one worker may call this, between two replies.
        """
        ...

    async def fail_sent_reply(self, channel: ChannelName, failure: FailedDelivery) -> bool:
        """Records that a sent reply never arrived. False when no such reply is known."""
        ...
