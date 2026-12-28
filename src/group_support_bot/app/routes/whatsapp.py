"""The address Meta calls. The only route that can be reached from the internet."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse

from group_support_bot.app.wiring import get_channel_webhook, get_message_store
from group_support_bot.pipeline.channel_updates import process_channel_update
from group_support_bot.shared.contracts import ChannelName
from group_support_bot.shared.ports import ChannelWebhook, MessageStore
from group_support_bot.shared.settings import Settings, get_settings

_MAX_BODY_BYTES = 3 * 1024 * 1024  # the largest notification Meta sends

router = APIRouter(prefix="/webhooks/whatsapp", tags=["whatsapp"])

Webhook = Annotated[ChannelWebhook, Depends(get_channel_webhook)]


@router.get("")
async def confirm_address(
    webhook: Webhook,
    mode: Annotated[str, Query(alias="hub.mode")] = "",
    verify_token: Annotated[str, Query(alias="hub.verify_token")] = "",
    challenge: Annotated[str, Query(alias="hub.challenge")] = "",
) -> PlainTextResponse:
    """Meta asks this once, when the address is entered in its app dashboard."""
    if mode != "subscribe" or not webhook.is_verify_token(verify_token):
        raise HTTPException(status.HTTP_403_FORBIDDEN)
    return PlainTextResponse(challenge)


@router.post("")
async def receive_notification(
    request: Request,
    webhook: Webhook,
    store: Annotated[MessageStore, Depends(get_message_store)],
    settings: Annotated[Settings, Depends(get_settings)],
    signature: Annotated[str, Header(alias="X-Hub-Signature-256")] = "",
) -> Response:
    """Saves what Meta reports. Anything Meta did not sign is refused unread."""
    body = await _read_body(request)
    if not webhook.is_signed(body, signature):
        raise HTTPException(status.HTTP_403_FORBIDDEN)
    await process_channel_update(
        ChannelName.WHATSAPP, webhook.read(body), store, settings.message_max_characters
    )
    return Response(status_code=status.HTTP_200_OK)


async def _read_body(request: Request) -> bytes:
    """The body, given up as soon as it is larger than anything Meta sends."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > _MAX_BODY_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE)
    return bytes(body)
