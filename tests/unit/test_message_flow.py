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
from group_support_bot.shared.settings import get_settings
from tests.unit.fakes import (
    GROUP,
    LOGIN_ISSUE,
    FakeModel,
    FakeSource,
    FakeStore,
    incoming_message,
)

MAX_ATTEMPTS = 3
NO_ANSWER = RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE)


async def process(
    store: FakeStore, model: FakeModel, source: FakeSource | None = None
) -> FlowResult:
    return await process_next_message(store, model, source or FakeSource(), get_settings())


async def store_with_message_from(
    sender_id: str, channel: ChannelName = ChannelName.SIMULATOR
) -> FakeStore:
    store = FakeStore(GROUP.model_copy(update={"channel": channel}))
    message = incoming_message(sender_id=sender_id)
    await intake.accept_message(channel, "grp_test", message, store, max_characters=100)
    return store


async def test_issue_from_a_listed_member_gets_a_reply_and_is_flagged() -> None:
    store = await store_with_message_from("asha")

    result = await process(store, FakeModel("issue"))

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

    await process(store, FakeModel(label))

    assert store.outcomes["msg_m1"] == MessageOutcome(label=MessageLabel(label), needs_person=False)


@pytest.mark.parametrize("model", [FakeModel(NO_ANSWER), FakeModel("not a label")])
async def test_message_is_flagged_for_a_person_only_after_the_last_attempt(
    model: FakeModel,
) -> None:
    store = await store_with_message_from("asha")

    for _ in range(MAX_ATTEMPTS - 1):
        assert await process(store, model) is FlowResult.FAILED
    assert store.outcomes == {}
    await process(store, model)

    assert store.outcomes["msg_m1"] == MessageOutcome(label=None, needs_person=True)
    assert await process(store, model) is FlowResult.NOTHING_WAITING


async def test_message_text_is_never_logged(capsys: pytest.CaptureFixture[str]) -> None:
    store = await store_with_message_from("asha")

    await process(store, FakeModel("issue"))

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

    await process(store, FakeModel("issue"))

    assert store.outcomes["msg_m1"].reply_delivery is expected


async def test_known_issue_is_answered_with_its_stored_solution_and_needs_no_person() -> None:
    store = await store_with_message_from("asha")
    source = FakeSource([LOGIN_ISSUE])

    await process(store, FakeModel("issue", "1"), source)

    outcome = store.outcomes["msg_m1"]
    assert outcome.reply_text is not None
    assert LOGIN_ISSUE.solution in outcome.reply_text
    assert not outcome.needs_person
    assert outcome.known_issue_id == LOGIN_ISSUE.known_issue_id
    assert source.tenant_ids == ["ten_test"]


@pytest.mark.parametrize(
    ("model", "source"),
    [
        (FakeModel("issue", "none"), FakeSource([LOGIN_ISSUE])),
        (FakeModel("issue", "7"), FakeSource([LOGIN_ISSUE])),
        (FakeModel("issue", NO_ANSWER), FakeSource([LOGIN_ISSUE])),
        (FakeModel("issue"), FakeSource()),
        (FakeModel("issue"), FakeSource(error=NO_ANSWER)),
    ],
    ids=["no match", "unknown number", "model fails", "no known issues", "tool server fails"],
)
async def test_issue_without_a_solution_is_noted_and_flagged(
    model: FakeModel, source: FakeSource
) -> None:
    store = await store_with_message_from("asha")

    assert await process(store, model, source) is FlowResult.FINISHED

    outcome = store.outcomes["msg_m1"]
    assert outcome.needs_person
    assert outcome.known_issue_id is None
    assert outcome.reply_text is not None
    assert LOGIN_ISSUE.solution not in outcome.reply_text


async def test_same_solution_is_not_given_twice_and_a_person_is_told() -> None:
    store = await store_with_message_from("asha")
    source = FakeSource([LOGIN_ISSUE])
    again = incoming_message("Still the same error", channel_message_id="m2")
    await intake.accept_message(ChannelName.SIMULATOR, "grp_test", again, store, max_characters=100)

    await process(store, FakeModel("issue", "1"), source)
    await process(store, FakeModel("issue", "1"), source)

    second = store.outcomes["msg_m2"]
    assert second.needs_person
    assert second.reply_text is not None
    assert LOGIN_ISSUE.solution not in second.reply_text


@pytest.mark.parametrize("sender_id", ["meera", "a-stranger"])
async def test_nothing_is_looked_up_for_someone_who_gets_no_reply(sender_id: str) -> None:
    store = await store_with_message_from(sender_id)
    source = FakeSource([LOGIN_ISSUE])

    await process(store, FakeModel("issue", "1"), source)

    assert source.tenant_ids == []
