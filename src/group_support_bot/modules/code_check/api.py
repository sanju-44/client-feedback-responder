"""Finds out whether a client's code explains an issue, as a LangGraph loop: the model says what to
look for, picks one of the files found, and reads it, again and again until the code explains it.
"""

from dataclasses import dataclass
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context

from group_support_bot.domain.code_rules import (
    EXPLAIN_INSTRUCTIONS,
    FROM_CODE_FINDING,
    IS_EXPLAINED,
    IS_NOT_EXPLAINED,
    NO_FILE,
    NOT_FROM_CODE_FINDING,
    PICK_INSTRUCTIONS,
    REVIEW_INSTRUCTIONS,
    SEARCH_INSTRUCTIONS,
)
from group_support_bot.shared.contracts import CodeFile
from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.ports import CodeSource, LanguageModel

_SEARCH, _PICK, _OPEN, _REVIEW, _EXPLAIN = "search", "pick_file", "open_file", "review", "explain"


@dataclass(frozen=True)
class CodeCheckLimits:
    """How much the model may look at and write for one issue."""

    max_files: int
    file_max_characters: int
    explanation_max_tokens: int


class _Progress(TypedDict):
    """What the loop knows so far. `code_by_name` holds the opened files, in their order."""

    report: str
    search_words: str
    found_files: list[CodeFile]
    next_file: str | None
    code_by_name: dict[str, str]
    is_explained: bool
    finding: str | None


@dataclass(frozen=True)
class _Means:
    tenant_id: str
    source: CodeSource
    model: LanguageModel
    limits: CodeCheckLimits


async def check_code(
    tenant_id: str, text: str, source: CodeSource, model: LanguageModel, limits: CodeCheckLimits
) -> str | None:
    """What our team is told about the code behind an issue. None when the client has no code here.

    The explanation is the model's own words, so it must never go to the client.
    """
    start = _Progress(
        report=text,
        search_words="",
        found_files=[],
        next_file=None,
        code_by_name={},
        is_explained=False,
        finding=NOT_FROM_CODE_FINDING,
    )
    # LangGraph can send every step, with the client's text, to LangSmith, an outside service. This
    # keeps it off whatever the environment says.
    with tracing_context(enabled=False):
        end = await _LOOP.ainvoke(start, context=_Means(tenant_id, source, model, limits))
    finding: str | None = end["finding"]
    return finding


async def _search(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    means = runtime.context
    words = await means.model.write(
        SEARCH_INSTRUCTIONS, _question(state), means.limits.explanation_max_tokens
    )
    found_files = await means.source.find_code_files(means.tenant_id, _asked_words(words, state))
    if found_files is None:
        return {"found_files": [], "finding": None}
    return {
        "search_words": words.strip(),
        "found_files": [
            file for file in found_files if file.file_name not in state["code_by_name"]
        ],
    }


async def _pick_file(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    file_by_number = {str(n): file for n, file in enumerate(state["found_files"], start=1)}
    files = "\n".join(
        f"{number}. {file.file_name}: {file.summary}\n   {file.matching_line}"
        for number, file in file_by_number.items()
    )
    choice = await runtime.context.model.choose(
        PICK_INSTRUCTIONS,
        f"Report:\n{state['report']}\n\nLooked for: {state['search_words']}\n\n"
        f"Files, the best match first:\n{files}",
        [*file_by_number, NO_FILE],
    )
    picked = file_by_number.get(choice)
    return {"next_file": None if picked is None else picked.file_name}


async def _open_file(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    means = runtime.context
    file_name = str(state["next_file"])
    code = await means.source.read_code_file(
        means.tenant_id,
        file_name,
        _asked_words(state["search_words"], state),
        means.limits.file_max_characters,
    )
    return {"code_by_name": {**state["code_by_name"], file_name: code}}


async def _review(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    verdict = await runtime.context.model.choose(
        REVIEW_INSTRUCTIONS, _question(state), [IS_EXPLAINED, IS_NOT_EXPLAINED]
    )
    return {"is_explained": verdict == IS_EXPLAINED}


async def _explain(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    means = runtime.context
    explanation = await means.model.write(
        EXPLAIN_INSTRUCTIONS, _question(state), means.limits.explanation_max_tokens
    )
    if not explanation.strip():
        raise RetryableError(ReasonCode.MODEL_ANSWER_UNUSABLE)
    file_names = ", ".join(state["code_by_name"])
    return {
        "finding": FROM_CODE_FINDING.format(explanation=explanation.strip(), file_names=file_names)
    }


def _after_searching(state: _Progress) -> str:
    return _PICK if state["found_files"] else END


def _after_picking(state: _Progress) -> str:
    return END if state["next_file"] is None else _OPEN


def _after_reviewing(state: _Progress, runtime: Runtime[_Means]) -> str:
    if state["is_explained"]:
        return _EXPLAIN
    return _SEARCH if len(state["code_by_name"]) < runtime.context.limits.max_files else END


def _asked_words(search_words: str, state: _Progress) -> str:
    """With the report's own words, because the model's alone found fewer of the right files."""
    return f"{search_words}\n{state['report']}"


def _question(state: _Progress) -> str:
    """The report, below the code opened so far."""
    files = [f"File {name}:\n{code}" for name, code in state["code_by_name"].items()]
    return "\n\n".join([*files, f"Report:\n{state['report']}"])


def _build_loop() -> CompiledStateGraph[_Progress, _Means, _Progress, _Progress]:
    loop = StateGraph(_Progress, context_schema=_Means)
    loop.add_node(_SEARCH, _search)
    loop.add_node(_PICK, _pick_file)
    loop.add_node(_OPEN, _open_file)
    loop.add_node(_REVIEW, _review)
    loop.add_node(_EXPLAIN, _explain)
    loop.add_edge(START, _SEARCH)
    loop.add_conditional_edges(_SEARCH, _after_searching, [_PICK, END])
    loop.add_conditional_edges(_PICK, _after_picking, [_OPEN, END])
    loop.add_edge(_OPEN, _REVIEW)
    loop.add_conditional_edges(_REVIEW, _after_reviewing, [_EXPLAIN, _SEARCH, END])
    loop.add_edge(_EXPLAIN, END)
    return loop.compile()


_LOOP = _build_loop()
