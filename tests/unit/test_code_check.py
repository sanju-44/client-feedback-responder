import pytest
from langsmith.utils import tracing_is_enabled

from group_support_bot.domain.code_rules import (
    EXPLAIN_QUESTION,
    NOT_FROM_CODE_FINDING,
    REVIEW_QUESTION,
)
from group_support_bot.modules.code_check.api import CodeCheckLimits, check_code
from group_support_bot.shared.errors import ReasonCode, RetryableError
from tests.unit.fakes import FakeCode, FakeModel

PROGRAM = {"Fee.java": "free from 10_000", "Zones.java": "AT is NEAR", "Tax.java": "1900"}
LIMITS = CodeCheckLimits(max_files=2, file_max_characters=100, explanation_max_tokens=50)
REPORT = "Why did I pay for the delivery to Austria?"
WORDS = "delivery fee limit"
EXPLANATION = "Delivery is free from 100 euros."


async def check(model: FakeModel, code: FakeCode) -> str | None:
    return await check_code("ten_test", REPORT, code, model, LIMITS)


async def test_code_that_explains_the_report_is_told_with_the_files_read() -> None:
    code = FakeCode(PROGRAM)
    model = FakeModel("yes", written=(WORDS, EXPLANATION))

    finding = await check(model, code)

    assert finding == f"{EXPLANATION}\n\nFiles read: Fee.java, Zones.java"
    assert code.opened == ["Fee.java", "Zones.java"]


async def test_model_decides_first_and_then_explains_with_the_same_code() -> None:
    model = FakeModel("yes", written=(WORDS, EXPLANATION))

    await check(model, FakeCode(PROGRAM))

    shown = f"File Fee.java:\nfree from 10_000\n\nFile Zones.java:\nAT is NEAR\n\nReport:\n{REPORT}"
    assert model.texts == [f"{shown}\n\n{REVIEW_QUESTION}"]
    assert model.writing_texts == [f"Report:\n{REPORT}", f"{shown}\n\n{EXPLAIN_QUESTION}"]


async def test_code_that_does_not_explain_the_report_is_told_without_a_reason() -> None:
    model = FakeModel("no", written=(WORDS, EXPLANATION))

    assert await check(model, FakeCode(PROGRAM)) == NOT_FROM_CODE_FINDING
    assert len(model.writing_texts) == 1


async def test_report_that_nothing_is_found_for_is_not_from_the_code() -> None:
    model = FakeModel("yes", written=(WORDS, EXPLANATION))

    assert await check(model, FakeCode({})) == NOT_FROM_CODE_FINDING
    assert model.texts == []


async def test_code_is_asked_for_with_the_models_words_and_the_reports_own() -> None:
    code = FakeCode({"Fee.java": "free from 10_000"})

    await check(FakeModel("yes", written=(WORDS, EXPLANATION)), code)

    assert code.asked_words == [f"{WORDS}\n{REPORT}"] * 2
    assert code.asked_characters == {LIMITS.file_max_characters}


async def test_client_without_code_gets_no_note() -> None:
    model = FakeModel("yes", written=(WORDS,))

    assert await check_code("ten_other", REPORT, FakeCode(PROGRAM), model, LIMITS) is None
    assert model.texts == []


@pytest.mark.parametrize("failing_step", ["search", "review", "explain"])
async def test_failed_model_can_be_tried_again(failing_step: str) -> None:
    failure = RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE)
    model = FakeModel(
        failure if failing_step == "review" else "yes",
        written=(failure,) if failing_step == "search" else (WORDS, failure),
    )

    with pytest.raises(RetryableError) as raised:
        await check(model, FakeCode(PROGRAM))

    assert raised.value.reason is ReasonCode.DEPENDENCY_UNAVAILABLE


async def test_empty_explanation_is_an_unusable_answer() -> None:
    with pytest.raises(RetryableError) as raised:
        await check(FakeModel("yes", written=(WORDS, " \n")), FakeCode(PROGRAM))

    assert raised.value.reason is ReasonCode.MODEL_ANSWER_UNUSABLE


async def test_nothing_is_sent_to_langsmith_even_when_the_environment_asks_for_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    is_enabled_by_step: list[bool | str] = []

    class WatchingModel(FakeModel):
        async def write(self, instructions: str, text: str, max_tokens: int) -> str:
            is_enabled_by_step.append(tracing_is_enabled())
            return await super().write(instructions, text, max_tokens)

    await check(WatchingModel("yes"), FakeCode(PROGRAM))

    assert is_enabled_by_step == [False, False]
