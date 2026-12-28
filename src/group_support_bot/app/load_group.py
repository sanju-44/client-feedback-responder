"""Creates or updates a group from a file: `python -m group_support_bot.app.load_group <file>`."""

import asyncio
import re
import sys
from pathlib import Path

from pydantic import BaseModel

from group_support_bot.app.main import load_settings_or_exit
from group_support_bot.app.wiring import close_connections, get_message_store
from group_support_bot.shared.contracts import ChannelName, Group

_PHONE_NUMBER = re.compile(r"\+?[\d\s()-]+")


class GroupFile(BaseModel):
    tenant_name: str
    group: Group


def with_plain_phone_numbers(group: Group) -> Group:
    """WhatsApp reports +91 98765 43210 as 919876543210, so the list must hold it that way."""
    if group.channel is not ChannelName.WHATSAPP:
        return group
    members = tuple(
        member.model_copy(update={"member_id": re.sub(r"\D", "", member.member_id)})
        if _PHONE_NUMBER.fullmatch(member.member_id)
        else member
        for member in group.members
    )
    return group.model_copy(update={"members": members})


async def load_group(path: Path) -> None:
    """The member list becomes exactly the one in the file. Messages are kept."""
    group_file = GroupFile.model_validate_json(path.read_text(encoding="utf-8"))
    try:
        await get_message_store().save_group(
            with_plain_phone_numbers(group_file.group), group_file.tenant_name
        )
    finally:
        await close_connections()


if __name__ == "__main__":
    load_settings_or_exit()
    asyncio.run(load_group(Path(sys.argv[1])))
