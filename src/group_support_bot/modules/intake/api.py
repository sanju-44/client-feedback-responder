"""Accepts messages from any chat channel and shows what was saved."""

from group_support_bot.shared.contracts import (
    ChannelName,
    Group,
    GroupMember,
    IncomingMessage,
    StoredMessage,
)
from group_support_bot.shared.errors import ReasonCode, RequestRejectedError
from group_support_bot.shared.ports import MessageStore


async def accept_message(
    channel: ChannelName,
    channel_group_id: str,
    message: IncomingMessage,
    store: MessageStore,
    max_characters: int,
) -> StoredMessage:
    """Checks and saves one message. Only listed members can be marked to get a reply."""
    group = _known(await store.find_channel_group(channel, channel_group_id))
    text = message.text.replace("\x00", "").strip()  # Postgres cannot store a null character
    if not text:
        raise RequestRejectedError(ReasonCode.EMPTY_MESSAGE)
    if len(text) > max_characters:
        raise RequestRejectedError(ReasonCode.MESSAGE_TOO_LONG)
    member = _find_member(group, message.sender_id)
    # A listed person goes by the name in the list, not by what they call themselves.
    sender_name = message.sender_name if member is None else member.name
    return await store.save_message(
        group,
        message.model_copy(update={"text": text, "sender_name": sender_name}),
        gets_reply=member is not None and member.gets_reply,
    )


async def list_messages(group_id: str, store: MessageStore, limit: int) -> list[StoredMessage]:
    """The group's newest messages, oldest first."""
    return await store.list_messages(await get_group(group_id, store), limit)


async def get_group(group_id: str, store: MessageStore) -> Group:
    """The group and its known members."""
    return _known(await store.find_group(group_id))


def _known(group: Group | None) -> Group:
    if group is None:
        raise RequestRejectedError(ReasonCode.UNKNOWN_GROUP)
    return group


def _find_member(group: Group, member_id: str) -> GroupMember | None:
    return next((member for member in group.members if member.member_id == member_id), None)
