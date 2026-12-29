"""Accepts messages from any chat channel, and shows or deletes what was saved."""

from group_support_bot.domain.image_rules import image_type_of
from group_support_bot.shared.contracts import (
    ChannelName,
    Group,
    GroupMember,
    Image,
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
    max_image_bytes: int,
) -> StoredMessage:
    """Checks and saves one message. Only listed members can be marked to get a reply."""
    group = _known(await store.find_channel_group(channel, channel_group_id))
    text = message.text.replace("\x00", "").strip()  # Postgres cannot store a null character
    if message.image is not None:
        _check_image(message.image, max_image_bytes)
    elif not text:
        raise RequestRejectedError(ReasonCode.EMPTY_MESSAGE)
    if len(text) > max_characters:
        raise RequestRejectedError(ReasonCode.MESSAGE_TOO_LONG)
    if message.reply_to_message_id is not None:
        await _check_quoted_message(group, message.reply_to_message_id, store)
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


async def delete_messages(channel: ChannelName, channel_group_id: str, store: MessageStore) -> int:
    """Deletes every message of a group on this channel. Returns how many there were."""
    return await store.delete_messages(
        _known(await store.find_channel_group(channel, channel_group_id))
    )


async def get_image(group_id: str, message_id: str, store: MessageStore) -> Image:
    """The image of one message."""
    group = await get_group(group_id, store)
    content = await store.find_image(group.tenant_id, group.group_id, message_id)
    if content is None:
        raise RequestRejectedError(ReasonCode.UNKNOWN_IMAGE)
    return _read_image(content)


async def list_earlier_messages(
    message: StoredMessage, store: MessageStore, limit: int
) -> list[StoredMessage]:
    """The messages that a reply answers, one behind the other, oldest first."""
    earlier: list[StoredMessage] = []
    answered_id = message.reply_to_message_id
    while answered_id is not None and len(earlier) < limit:
        answered = await store.find_message(message.tenant_id, message.group_id, answered_id)
        if answered is None:
            break
        earlier.insert(0, answered)
        answered_id = answered.reply_to_message_id
    return earlier


async def get_group(group_id: str, store: MessageStore) -> Group:
    """The group and its known members."""
    return _known(await store.find_group(group_id))


def _known(group: Group | None) -> Group:
    if group is None:
        raise RequestRejectedError(ReasonCode.UNKNOWN_GROUP)
    return group


def _check_image(content: bytes, max_bytes: int) -> None:
    if len(content) > max_bytes:
        raise RequestRejectedError(ReasonCode.IMAGE_TOO_LARGE)
    _read_image(content)


def _read_image(content: bytes) -> Image:
    image_type = image_type_of(content)
    if image_type is None:
        raise RequestRejectedError(ReasonCode.IMAGE_TYPE_UNSUPPORTED)
    return Image(image_type=image_type, content=content)


async def _check_quoted_message(group: Group, message_id: str, store: MessageStore) -> None:
    """A reply can only answer a message of its own group."""
    if await store.find_message(group.tenant_id, group.group_id, message_id) is None:
        raise RequestRejectedError(ReasonCode.UNKNOWN_QUOTED_MESSAGE)


def _find_member(group: Group, member_id: str) -> GroupMember | None:
    return next((member for member in group.members if member.member_id == member_id), None)
