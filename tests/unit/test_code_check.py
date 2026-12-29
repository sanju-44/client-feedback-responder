import pytest
from langsmith.utils import tracing_is_enabled

from group_support_bot.domain.code_rules import NOT_FROM_CODE_FINDING
from group_support_bot.modules.code_check.api import CodeCheckLimits, check_code
from group_support_bot.shared.errors import ReasonCode, RetryableError
from tests.unit.fakes import FakeCode, FakeModel

PROGRAM = {"Fee.java": "free from 10_000", "Zones.java": "AT is NEAR", "Tax.java": "1900"}
LIMITS = CodeCheckLimits(max_files=2, file_max_characters=100, explanation_max_tokens=50)
REPORT = "Why did I pay for the delivery to Austria?"


async def check(model: FakeModel, code: FakeCode) -> str | None:
    return await check_code("ten_test", REPORT, code, model, LIMITS)


async def test_code_that_explains_the_report_is_told_with_the_files_read() -> None:
    code = FakeCode(PROGRAM)
    model = FakeModel("1", "yes")

    finding = await check(model, code)

    assert finding == "Delivery is free from 100 euros.\n\nFiles read: Fee.java"
    assert code.opened == ["Fee.java"]
    picking, reviewing = model.texts
    assert "2. Zones.java: About Zones.java\n   AT is NEAR" in picking
    assert "free from 10_000" in reviewing
    searching, explaining = model.writing_texts
    assert "free from 10_000" not in searching
    assert "free from 10_000" in explaining
    assert REPORT in explaining


async def test_next_search_sees_the_opened_code_and_does_not_offer_it_again() -> None:
    code = FakeCode(PROGRAM)
    model = FakeModel("1", "no", "1", "yes")

    finding = await check(model, code)

    assert code.opened == ["Fee.java", "Zones.java"]
    assert finding is not None
    assert finding.endswith("Files read: Fee.java, Zones.java")
    assert "free from 10_000" in model.writing_texts[1]
    assert "Fee.java" not in model.texts[2]


async def test_loop_stops_after_exactly_the_most_files() -> None:
    code = FakeCode(PROGRAM)

    assert await check(FakeModel("1", "no", "1", "no"), code) == NOT_FROM_CODE_FINDING
    assert code.opened == ["Fee.java", "Zones.java"]


async def test_loop_stops_when_nothing_else_is_found() -> None:
    code = FakeCode({"Fee.java": "free from 10_000"})

    assert await check(FakeModel("1", "no"), code) == NOT_FROM_CODE_FINDING
    assert code.opened == ["Fee.java"]


async def test_report_that_no_file_is_about_is_not_from_the_code() -> None:
    code = FakeCode(PROGRAM)

    assert await check(FakeModel("none"), code) == NOT_FROM_CODE_FINDING
    assert code.opened == []


@pytest.mark.parametrize(("length", "is_cut"), [(100, False), (101, True)])
async def test_only_a_file_over_the_limit_is_shortened(length: int, is_cut: bool) -> None:
    model = FakeModel("1", "yes")

    await check(model, FakeCode({"Long.java": "x" * length}))

    explaining = model.writing_texts[-1]
    assert ("x" * 100 + "…" in explaining) is is_cut
    assert "x" * 101 not in explaining


async def test_client_without_code_gets_no_note() -> None:
    model = FakeModel("1")

    assert await check_code("ten_other", REPORT, FakeCode(PROGRAM), model, LIMITS) is None
    assert model.texts == []


async def test_failed_model_can_be_tried_again() -> None:
    model = FakeModel("1", RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE))

    with pytest.raises(RetryableError) as raised:
        await check(model, FakeCode(PROGRAM))

    assert raised.value.reason is ReasonCode.DEPENDENCY_UNAVAILABLE


async def test_empty_explanation_is_an_unusable_answer() -> None:
    with pytest.raises(RetryableError) as raised:
        await check(FakeModel("1", "yes", written=" \n"), FakeCode(PROGRAM))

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

    await check(WatchingModel("1", "yes"), FakeCode(PROGRAM))

    assert is_enabled_by_step == [False, False]
