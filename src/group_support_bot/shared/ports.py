"""Interfaces to outside services, as typing.Protocol classes.

A port exists only where a swap is realistic (storage, a model, another company's API), is named
by its role and never by a tool, and is added together with its first adapter.
"""

from collections.abc import Sequence
from typing import Protocol

from group_support_bot.shared.contracts import (
    Group,
    IncomingMessage,
    MessageOutcome,
    StoredMessage,
)


class LanguageModel(Protocol):
    async def choose(self, instructions: str, text: str, options: Sequence[str]) -> str:
        """The one option that fits the text. Raises RetryableError when there is no answer."""
        ...


class MessageStore(Protocol):
    async def find_group(self, group_id: str) -> Group | None: ...

    async def save_message(
        self, group: Group, message: IncomingMessage, gets_reply: bool
    ) -> StoredMessage:
        """Saves a message once. A repeat returns the message saved the first time."""
        ...

    async def list_messages(self, group: Group, limit: int) -> list[StoredMessage]:
        """The group's newest messages, oldest first."""
        ...

    async def next_waiting_message(self) -> StoredMessage | None:
        """The oldest unsorted message of any client."""
        ...

    async def count_failed_attempt(self, message: StoredMessage) -> int:
        """Adds one failed attempt and returns how many there are."""
        ...

    async def save_outcome(self, message: StoredMessage, outcome: MessageOutcome) -> None:
        """Finishes a message and posts its reply, together. Does nothing if already finished."""
        ...
