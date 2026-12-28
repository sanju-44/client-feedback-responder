import pytest

from group_support_bot.modules.intake import api as intake
from group_support_bot.pipeline.message_flow import FlowResult, process_next_message
from group_support_bot.shared.contracts import (
    ChannelName,
    DeliveryStatus,
    MessageLabel,
    MessageOutcome,
)
from group_support_bot.shared.errors import ReasonCode, RetryableError
from tests.unit.fakes import GROUP, FakeModel, FakeStore, incoming_message

MAX_ATTEMPTS = 3
NO_ANSWER = RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE)


async def store_with_message_from(
    sender_id: str, channel: ChannelName = ChannelName.SIMULATOR
) -> FakeStore:
    store = FakeStore(GROUP.model_copy(update={"channel": channel}))
    message = incoming_message(sender_id=sender_id)
    await intake.accept_message(channel, "grp_test", message, store, max_characters=100)
    return store


async def test_issue_from_a_listed_member_gets_a_reply_and_is_flagged() -> None:
    store = await store_with_message_from("asha")

    result = await process_next_message(store, FakeModel("issue"), MAX_ATTEMPTS)

    assert result is FlowResult.FINISHED
    outcome = store.outcomes["msg_m1"]
    assert outcome.label is MessageLabel.ISSUE
    assert outcome.needs_person
    assert outcome.reply_text is not None
    assert "Asha" in outcome.reply_text


@pytest.mark.parametrize(
    ("sender_id", "label"),
    [
        ("asha", "suggestion"),
        ("asha", "other"),
        ("meera", "issue"),
        ("a-stranger", "issue"),
    ],
)
async def test_every_other_message_is_sorted_without_a_reply(sender_id: str, label: str) -> None:
    store = await store_with_message_from(sender_id)

    await process_next_message(store, FakeModel(label), MAX_ATTEMPTS)

    assert store.outcomes["msg_m1"] == MessageOutcome(label=MessageLabel(label), needs_person=False)


@pytest.mark.parametrize("model", [FakeModel(NO_ANSWER), FakeModel("not a label")])
async def test_message_is_flagged_for_a_person_only_after_the_last_attempt(
    model: FakeModel,
) -> None:
    store = await store_with_message_from("asha")

    for _ in range(MAX_ATTEMPTS - 1):
        assert await process_next_message(store, model, MAX_ATTEMPTS) is FlowResult.FAILED
    assert store.outcomes == {}
    await process_next_message(store, model, MAX_ATTEMPTS)

    assert store.outcomes["msg_m1"] == MessageOutcome(label=None, needs_person=True)
    assert await process_next_message(store, model, MAX_ATTEMPTS) is FlowResult.NOTHING_WAITING


async def test_message_text_is_never_logged(capsys: pytest.CaptureFixture[str]) -> None:
    store = await store_with_message_from("asha")

    await process_next_message(store, FakeModel("issue"), MAX_ATTEMPTS)

    logged = capsys.readouterr().out
    assert "message.sorted" in logged
    assert "login page" not in logged
    assert "Asha" not in logged


@pytest.mark.parametrize(
    ("channel", "expected"),
    [
        (ChannelName.SIMULATOR, DeliveryStatus.SENT),
        (ChannelName.WHATSAPP, DeliveryStatus.WAITING),
    ],
)
async def test_only_a_real_channel_has_to_send_the_reply(
    channel: ChannelName, expected: DeliveryStatus
) -> None:
    store = await store_with_message_from("asha", channel)

    await process_next_message(store, FakeModel("issue"), MAX_ATTEMPTS)

    assert store.outcomes["msg_m1"].reply_delivery is expected
