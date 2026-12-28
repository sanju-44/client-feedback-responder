"""Group chats: send a message, and read the group and its messages."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from group_support_bot.app.schemas import (
    GroupResponse,
    MessageListResponse,
    MessageResponse,
    SavedMessageResponse,
    SendMessageRequest,
)
from group_support_bot.app.wiring import get_message_store
from group_support_bot.modules.intake import api as intake
from group_support_bot.shared.contracts import ChannelName, IncomingMessage
from group_support_bot.shared.ports import MessageStore
from group_support_bot.shared.settings import Settings, get_settings

router = APIRouter(prefix="/v1/groups", tags=["groups"])

Store = Annotated[MessageStore, Depends(get_message_store)]
CurrentSettings = Annotated[Settings, Depends(get_settings)]


@router.get("/{group_id}")
async def read_group(group_id: str, store: Store) -> GroupResponse:
    """The group and its known members."""
    group = await intake.get_group(group_id, store)
    return GroupResponse.model_validate(group, from_attributes=True)


@router.post("/{group_id}/messages", status_code=status.HTTP_202_ACCEPTED)
async def send_message(
    group_id: str, request: SendMessageRequest, store: Store, settings: CurrentSettings
) -> SavedMessageResponse:
    """Saves a message in a simulated group; a real one is not found here. The worker sorts it
    afterwards, so the answer never waits for the model.
    """
    message = await intake.accept_message(
        ChannelName.SIMULATOR,
        group_id,
        IncomingMessage(channel_message_id=request.message_id, **request.model_dump()),
        store,
        settings.message_max_characters,
    )
    return SavedMessageResponse(message_id=message.message_id, status=message.status)


@router.get("/{group_id}/messages")
async def list_messages(
    group_id: str, store: Store, settings: CurrentSettings
) -> MessageListResponse:
    """The group's newest messages with their labels, oldest first."""
    messages = await intake.list_messages(group_id, store, settings.message_page_size)
    return MessageListResponse(
        messages=[
            MessageResponse.model_validate(message, from_attributes=True) for message in messages
        ]
    )
