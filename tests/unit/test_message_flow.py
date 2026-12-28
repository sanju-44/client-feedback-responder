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
    PNG_IMAGE,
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
    await intake.accept_message(
        channel, "grp_test", message, store, max_characters=100, max_image_bytes=100
    )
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
        ("asha", "solved"),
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


async def test_message_text_and_what_an_image_shows_are_never_logged(
    capsys: pytest.CaptureFixture[str],
) -> None:
    store = await store_with_image("The login page is broken")

    await process(store, FakeModel("issue", description="Error 500"))

    logged = capsys.readouterr().out
    assert "message.sorted" in logged
    assert "login page" not in logged
    assert "Error 500" not in logged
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
    await intake.accept_message(
        ChannelName.SIMULATOR, "grp_test", again, store, max_characters=100, max_image_bytes=100
    )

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


async def test_reply_is_sorted_and_looked_up_with_the_messages_it_answers() -> None:
    store = await store_with_message_from("asha")
    model = FakeModel("other", "issue", "1", "none")
    await process(store, model)
    reply = incoming_message(
        "It still happens", channel_message_id="m2", reply_to_message_id="msg_m1"
    )
    await intake.accept_message(
        ChannelName.SIMULATOR, "grp_test", reply, store, max_characters=100, max_image_bytes=100
    )

    await process(store, model, FakeSource([LOGIN_ISSUE]))

    first, sorted_text, matched_in_thread, matched_alone = model.texts
    assert first == "The login page is broken"
    assert "The login page is broken" not in matched_alone
    for text in (sorted_text, matched_in_thread):
        assert "The login page is broken" in text
        assert "It still happens" in text
    assert store.outcomes["msg_m2"].known_issue_id == LOGIN_ISSUE.known_issue_id


async def test_message_that_says_solved_closes_the_issues_above_it_and_nothing_else() -> None:
    store = FakeStore()
    thread = [("asha", "issue"), ("meera", "other"), ("asha", "issue"), ("meera", "solved")]
    for number, (sender_id, label) in enumerate(thread, start=1):
        message = incoming_message(
            sender_id=sender_id,
            channel_message_id=f"m{number}",
            reply_to_message_id=f"msg_m{number - 1}" if number > 1 else None,
        )
        await intake.accept_message(
            ChannelName.SIMULATOR, "grp_test", message, store, max_characters=100, max_image_bytes=1
        )
        await process(store, FakeModel(label))

    assert store.outcomes["msg_m4"] == MessageOutcome(
        label=MessageLabel.SOLVED, needs_person=False, solved_message_ids=("msg_m1", "msg_m3")
    )
    assert store.outcomes["msg_m3"].solved_message_ids == ()


async def store_with_image(caption: str = "") -> FakeStore:
    store = FakeStore()
    message = incoming_message(caption, image=PNG_IMAGE)
    await intake.accept_message(
        ChannelName.SIMULATOR, "grp_test", message, store, max_characters=100, max_image_bytes=100
    )
    return store


@pytest.mark.parametrize("caption", ["", "See this"])
async def test_image_is_sorted_and_looked_up_by_what_it_shows(caption: str) -> None:
    store = await store_with_image(caption)
    model = FakeModel("issue", "1", description="The login page\nshows error 500")

    await process(store, model, FakeSource([LOGIN_ISSUE]))

    sorted_text, matched_text = model.texts
    assert sorted_text == f"{caption} [photo: The login page shows error 500]".strip()
    assert sorted_text in matched_text
    assert store.outcomes["msg_m1"].known_issue_id == LOGIN_ISSUE.known_issue_id


async def test_reply_to_an_image_is_read_with_what_the_image_shows() -> None:
    store = await store_with_image()
    model = FakeModel("other", description="The login page shows error 500")
    await process(store, model)
    reply = incoming_message("Same here", channel_message_id="m2", reply_to_message_id="msg_m1")
    await intake.accept_message(
        ChannelName.SIMULATOR, "grp_test", reply, store, max_characters=100, max_image_bytes=100
    )

    await process(store, model)

    assert "Asha: [photo: The login page shows error 500]\n" in model.texts[-1]
    assert model.images == [PNG_IMAGE]


async def test_image_is_looked_at_once_when_sorting_is_tried_again() -> None:
    store = await store_with_image()
    model = FakeModel(NO_ANSWER, "other")

    assert await process(store, model) is FlowResult.FAILED
    assert await process(store, model) is FlowResult.FINISHED

    assert model.images == [PNG_IMAGE]
    assert store.outcomes["msg_m1"].label is MessageLabel.OTHER


@pytest.mark.parametrize("description", [NO_ANSWER, " "], ids=["no answer", "nothing said"])
async def test_image_that_nobody_can_describe_is_flagged_after_the_last_attempt(
    description: str | RetryableError,
) -> None:
    store = await store_with_image("See this")
    model = FakeModel("issue", description=description)

    for _ in range(MAX_ATTEMPTS - 1):
        assert await process(store, model) is FlowResult.FAILED
    assert store.outcomes == {}
    await process(store, model)

    assert store.outcomes["msg_m1"] == MessageOutcome(label=None, needs_person=True)
    assert model.texts == []


@pytest.mark.parametrize(
    ("in_thread", "alone", "expected"),
    [("1", "2", "export-empty"), ("none", "2", None)],
    ids=["its own match wins", "no match in the thread"],
)
async def test_reply_about_something_else_does_not_get_the_solution_for_the_message_above(
    in_thread: str, alone: str, expected: str | None
) -> None:
    store = await store_with_message_from("asha")
    model = FakeModel("other", "issue", in_thread, alone)
    await process(store, model)
    reply = incoming_message(
        "Solved, but the export is empty", channel_message_id="m2", reply_to_message_id="msg_m1"
    )
    await intake.accept_message(
        ChannelName.SIMULATOR, "grp_test", reply, store, max_characters=100, max_image_bytes=100
    )
    export_issue = LOGIN_ISSUE.model_copy(update={"known_issue_id": "export-empty"})

    await process(store, model, FakeSource([LOGIN_ISSUE, export_issue]))

    outcome = store.outcomes["msg_m2"]
    assert outcome.known_issue_id == expected
    assert outcome.needs_person is (expected is None)
