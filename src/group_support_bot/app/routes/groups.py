"""Group chats: send a message, read the group and its messages, and delete them."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from group_support_bot.app.schemas import (
    DeletedMessagesResponse,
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

# `nosniff`: the browser shows the file as the image it is, and never guesses another type.
_IMAGE_HEADERS = {
    "Cache-Control": "private, max-age=86400, immutable",
    "X-Content-Type-Options": "nosniff",
}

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
        IncomingMessage(
            channel_message_id=request.message_id,
            image=request.image,  # model_dump would turn it into Base64 again
            **request.model_dump(exclude={"image"}),
        ),
        store,
        settings.message_max_characters,
        settings.image_max_bytes,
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


@router.delete("/{group_id}/messages")
async def delete_messages(group_id: str, store: Store) -> DeletedMessagesResponse:
    """Deletes every message of a simulated group; a real one is not found here."""
    deleted_count = await intake.delete_messages(ChannelName.SIMULATOR, group_id, store)
    return DeletedMessagesResponse(deleted_count=deleted_count)


@router.get("/{group_id}/messages/{message_id}/image", response_class=Response)
async def read_image(group_id: str, message_id: str, store: Store) -> Response:
    """The image of a message. It never changes, so the browser may keep it."""
    image = await intake.get_image(group_id, message_id, store)
    return Response(image.content, media_type=image.image_type, headers=_IMAGE_HEADERS)
