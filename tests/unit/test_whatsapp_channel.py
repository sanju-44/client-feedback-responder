import json
from collections.abc import Callable

import httpx
import pytest

from group_support_bot.adapters.whatsapp_channel import WhatsAppChannel, WhatsAppWebhook
from group_support_bot.shared.contracts import FailedDelivery
from group_support_bot.shared.errors import NeedsReviewError, ReasonCode, RetryableError
from tests.unit.test_reply_delivery import REPLY
from tests.unit.whatsapp_samples import (
    APP_SECRET,
    PHONE_NUMBER_ID,
    SENDER,
    VERIFY_TOKEN,
    notification,
    signature_of,
    text_message,
)

WEBHOOK = WhatsAppWebhook(APP_SECRET, VERIFY_TOKEN)


def channel_answering(answer: Callable[[httpx.Request], httpx.Response]) -> WhatsAppChannel:
    client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    return WhatsAppChannel(client, "https://meta.test/v27.0", "a-made-up-token")


def error_answer(code: int, status: int = 400) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": "a private value"}})


def raising(error: type[httpx.HTTPError]) -> Callable[[httpx.Request], httpx.Response]:
    def answer(request: httpx.Request) -> httpx.Response:
        raise error("no answer")

    return answer


def test_only_the_right_signature_and_token_are_accepted() -> None:
    body = notification([text_message()])

    assert WEBHOOK.is_signed(body, signature_of(body))
    assert not WEBHOOK.is_signed(body + b" ", signature_of(body))
    assert not WEBHOOK.is_signed(body, signature_of(body, secret="another-secret"))  # noqa: S106
    assert not WEBHOOK.is_signed(body, "")
    assert WEBHOOK.is_verify_token(VERIFY_TOKEN)
    assert not WEBHOOK.is_verify_token("")


def test_text_message_is_read_with_its_sender() -> None:
    (received,) = WEBHOOK.read(notification([text_message("It broke")])).messages

    assert received.channel_group_id == PHONE_NUMBER_ID
    assert received.message.sender_id == SENDER
    assert received.message.sender_name == "Asha"
    assert received.message.text == "It broke"
    assert received.message.channel_message_id == "wamid.question"


def test_sender_without_a_phone_number_is_known_by_user_id() -> None:
    message = text_message()
    del message["from"]

    (received,) = WEBHOOK.read(notification([message])).messages

    assert received.message.sender_id == "IN.42"
    assert received.message.sender_name == "Asha"


def test_unreadable_parts_are_left_out_and_the_rest_is_kept() -> None:
    messages = [
        {"id": "wamid.image", "type": "image", "from": SENDER},
        {"id": "wamid.broken", "type": "text", "from": SENDER},
        text_message(),
    ]

    (received,) = WEBHOOK.read(notification(messages)).messages

    assert received.message.channel_message_id == "wamid.question"


@pytest.mark.parametrize("body", [b"", b"[]", b'{"entry": 1}', b'{"entry": [{"changes": [{}]}]}'])
def test_unreadable_notification_is_empty(body: bytes) -> None:
    update = WEBHOOK.read(body)

    assert (update.messages, update.failed_deliveries) == ((), ())


def test_only_failed_statuses_are_reported() -> None:
    statuses = [
        {"id": "wamid.1", "status": "delivered"},
        {"id": "wamid.2", "status": "failed", "errors": [{"code": 131047}]},
    ]

    update = WEBHOOK.read(notification(statuses=statuses))

    assert update.failed_deliveries == (
        FailedDelivery(channel_group_id=PHONE_NUMBER_ID, channel_message_id="wamid.2"),
    )


async def test_reply_goes_to_the_sender_and_quotes_the_message() -> None:
    requests: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"messages": [{"id": "wamid.reply"}]})

    assert await channel_answering(answer).send_reply(REPLY) == "wamid.reply"

    (request,) = requests
    sent = json.loads(request.content)
    assert request.url == "https://meta.test/v27.0/1001/messages"
    assert request.headers["Authorization"] == "Bearer a-made-up-token"
    assert sent["to"] == "910000000001"
    assert sent["context"] == {"message_id": "wamid.question"}
    assert sent["text"]["body"] == "Noted"


async def test_reply_to_someone_without_a_phone_number_uses_the_user_id() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        sent = json.loads(request.content)
        assert sent["recipient"] == "IN.42"
        assert "to" not in sent
        return httpx.Response(200, json={"messages": [{"id": "wamid.reply"}]})

    reply = REPLY.model_copy(update={"recipient_id": "IN.42"})

    assert await channel_answering(answer).send_reply(reply) == "wamid.reply"


@pytest.mark.parametrize(
    "answer", [raising(httpx.ConnectError), lambda _: error_answer(130429, status=429)]
)
async def test_reply_that_was_certainly_not_sent_can_be_tried_again(
    answer: Callable[[httpx.Request], httpx.Response],
) -> None:
    with pytest.raises(RetryableError):
        await channel_answering(answer).send_reply(REPLY)


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (lambda _: error_answer(190, status=401), ReasonCode.REPLY_REFUSED),
        (lambda _: error_answer(131047), ReasonCode.REPLY_REFUSED),
        (raising(httpx.ReadTimeout), ReasonCode.REPLY_UNCONFIRMED),
        (lambda _: httpx.Response(502, text="bad gateway"), ReasonCode.REPLY_UNCONFIRMED),
        (lambda _: httpx.Response(200, json={}), ReasonCode.REPLY_UNCONFIRMED),
    ],
)
async def test_reply_that_may_have_arrived_or_was_refused_needs_a_person(
    answer: Callable[[httpx.Request], httpx.Response],
    reason: ReasonCode,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(NeedsReviewError) as raised:
        await channel_answering(answer).send_reply(REPLY)

    assert raised.value.reason is reason
    assert "a private value" not in capsys.readouterr().out
