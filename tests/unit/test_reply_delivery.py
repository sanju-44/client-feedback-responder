import pytest

from group_support_bot.pipeline.message_flow import FlowResult
from group_support_bot.pipeline.reply_delivery import deliver_next_reply
from group_support_bot.shared.contracts import OutgoingReply
from group_support_bot.shared.errors import NeedsReviewError, ReasonCode, RetryableError
from tests.unit.fakes import FakeStore

MAX_ATTEMPTS = 3
REPLY = OutgoingReply(
    message_id="msg_reply",
    tenant_id="ten_test",
    channel_group_id="1001",
    recipient_id="910000000001",
    quoted_message_id="wamid.question",
    text="Noted",
)


class FakeChannel:
    """Sends nothing: returns a fixed message ID, or raises a fixed error."""

    def __init__(self, answer: str | RetryableError | NeedsReviewError) -> None:
        self._answer = answer
        self.send_count = 0

    async def send_reply(self, reply: OutgoingReply) -> str:
        self.send_count += 1
        if isinstance(self._answer, str):
            return self._answer
        raise self._answer


async def test_waiting_reply_is_sent_once() -> None:
    store = FakeStore(waiting_replies=[REPLY])
    channel = FakeChannel("wamid.reply")

    assert await deliver_next_reply(store, channel, MAX_ATTEMPTS) is FlowResult.FINISHED
    assert await deliver_next_reply(store, channel, MAX_ATTEMPTS) is FlowResult.NOTHING_WAITING

    assert store.sent_ids == ["wamid.reply"]
    assert channel.send_count == 1


async def test_reply_that_was_not_sent_is_tried_again_until_the_last_attempt() -> None:
    store = FakeStore(waiting_replies=[REPLY])
    channel = FakeChannel(RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE))

    for _ in range(MAX_ATTEMPTS - 1):
        assert await deliver_next_reply(store, channel, MAX_ATTEMPTS) is FlowResult.FAILED
    assert store.failed_replies == []
    await deliver_next_reply(store, channel, MAX_ATTEMPTS)

    assert store.failed_replies == [REPLY]
    assert await deliver_next_reply(store, channel, MAX_ATTEMPTS) is FlowResult.NOTHING_WAITING


@pytest.mark.parametrize("reason", [ReasonCode.REPLY_REFUSED, ReasonCode.REPLY_UNCONFIRMED])
async def test_refused_or_unconfirmed_reply_is_never_sent_again(reason: ReasonCode) -> None:
    store = FakeStore(waiting_replies=[REPLY])
    channel = FakeChannel(NeedsReviewError(reason))

    await deliver_next_reply(store, channel, MAX_ATTEMPTS)
    await deliver_next_reply(store, channel, MAX_ATTEMPTS)

    assert store.failed_replies == [REPLY]
    assert channel.send_count == 1
