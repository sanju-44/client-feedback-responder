"""Accepts messages from any chat channel and shows what was saved."""

from group_support_bot.shared.contracts import Group, IncomingMessage, StoredMessage
from group_support_bot.shared.errors import ReasonCode, RequestRejectedError
from group_support_bot.shared.ports import MessageStore


async def accept_message(
    group_id: str, message: IncomingMessage, store: MessageStore, max_characters: int
) -> StoredMessage:
    """Checks and saves one message. Only listed members can be marked to get a reply."""
    group = await get_group(group_id, store)
    text = message.text.replace("\x00", "").strip()  # Postgres cannot store a null character
    if not text:
        raise RequestRejectedError(ReasonCode.EMPTY_MESSAGE)
    if len(text) > max_characters:
        raise RequestRejectedError(ReasonCode.MESSAGE_TOO_LONG)
    return await store.save_message(
        group, message.model_copy(update={"text": text}), _gets_reply(group, message.sender_id)
    )


async def list_messages(group_id: str, store: MessageStore, limit: int) -> list[StoredMessage]:
    """The group's newest messages, oldest first."""
    return await store.list_messages(await get_group(group_id, store), limit)


async def get_group(group_id: str, store: MessageStore) -> Group:
    """The group and its known members."""
    group = await store.find_group(group_id)
    if group is None:
        raise RequestRejectedError(ReasonCode.UNKNOWN_GROUP)
    return group


def _gets_reply(group: Group, sender_id: str) -> bool:
    return any(member.gets_reply for member in group.members if member.member_id == sender_id)
