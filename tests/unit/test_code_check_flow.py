import pytest

from group_support_bot.modules.intake import api as intake
from group_support_bot.pipeline.code_check import check_next_code
from group_support_bot.pipeline.message_flow import FlowResult, process_next_message
from group_support_bot.shared.contracts import ChannelName, KnownIssue
from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.settings import get_settings
from tests.unit.fakes import (
    LOGIN_ISSUE,
    FakeCode,
    FakeModel,
    FakeSource,
    FakeStore,
    incoming_message,
)

NO_ANSWER = RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE)
PROGRAM = {"Fee.java": "free from 10_000"}


async def sorted_store(
    *answers: str | RetryableError,
    sender_id: str = "asha",
    known_issues: tuple[KnownIssue, ...] = (LOGIN_ISSUE,),
) -> FakeStore:
    """A store with one message that was just sorted with these answers of the model."""
    store = FakeStore()
    await intake.accept_message(
        ChannelName.SIMULATOR,
        "grp_test",
        incoming_message("I paid for the delivery", sender_id=sender_id),
        store,
        max_characters=100,
        max_image_bytes=100,
    )
    await process_next_message(store, FakeModel(*answers), FakeSource(known_issues), get_settings())
    return store


async def test_issue_without_a_known_issue_is_answered_first_and_then_checked() -> None:
    store = await sorted_store("issue", "none")
    reply_text = store.outcomes["msg_m1"].reply_text
    model = FakeModel("1", "yes")

    result = await check_next_code(store, FakeCode(PROGRAM), model, get_settings())

    assert result is FlowResult.FINISHED
    (message,) = store.messages
    assert message.code_finding == "Delivery is free from 100 euros.\n\nFiles read: Fee.java"
    assert reply_text is not None
    assert "100 euros" not in reply_text
    assert "I paid for the delivery" in model.texts[0]
    assert (
        await check_next_code(store, FakeCode(PROGRAM), model, get_settings())
        is FlowResult.NOTHING_WAITING
    )


@pytest.mark.parametrize(
    ("answers", "sender_id"),
    [
        (("issue", "1"), "asha"),
        (("issue", NO_ANSWER), "asha"),
        (("suggestion",), "asha"),
        (("issue",), "meera"),
    ],
)
async def test_every_other_message_is_not_checked(
    answers: tuple[str | RetryableError, ...], sender_id: str
) -> None:
    store = await sorted_store(*answers, sender_id=sender_id)
    code = FakeCode(PROGRAM)

    result = await check_next_code(store, code, FakeModel("1", "yes"), get_settings())

    assert result is FlowResult.NOTHING_WAITING
    assert code.opened == []


@pytest.mark.parametrize(
    ("code", "model"),
    [
        (FakeCode(PROGRAM, error=NO_ANSWER), FakeModel("1")),
        (FakeCode(PROGRAM), FakeModel(NO_ANSWER)),
    ],
)
async def test_failed_check_leaves_no_note_and_is_not_tried_again(
    code: FakeCode, model: FakeModel, capsys: pytest.CaptureFixture[str]
) -> None:
    store = await sorted_store("issue", "none")

    await check_next_code(store, code, model, get_settings())

    (message,) = store.messages
    assert message.code_finding is None
    assert not message.needs_code_check
    assert store.outcomes["msg_m1"].needs_person
    logged = capsys.readouterr().out
    assert "code.check_failed" in logged
    assert "delivery" not in logged
