"""Finds out whether a client's code explains an issue, in the steps of a LangGraph graph: the model
says what to look for, reads the best files found together, decides, and explains.
"""

from dataclasses import dataclass
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context

from group_support_bot.domain.code_rules import (
    EXPLAIN_QUESTION,
    FROM_CODE_FINDING,
    IS_EXPLAINED,
    IS_NOT_EXPLAINED,
    NOT_FROM_CODE_FINDING,
    READ_INSTRUCTIONS,
    REVIEW_QUESTION,
    SEARCH_INSTRUCTIONS,
)
from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.ports import CodeSource, LanguageModel

_SEARCH, _OPEN, _REVIEW, _EXPLAIN = "search", "open_files", "review", "explain"


@dataclass(frozen=True)
class CodeCheckLimits:
    """How much the model may read and write for one issue."""

    max_files: int
    file_max_characters: int
    explanation_max_tokens: int


class _Progress(TypedDict):
    """What is known so far."""

    report: str
    search_words: str
    found_files: list[str]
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
        code_by_name={},
        is_explained=False,
        finding=NOT_FROM_CODE_FINDING,
    )
    # LangGraph can send every step, with the client's text, to LangSmith, an outside service. This
    # keeps it off whatever the environment says.
    with tracing_context(enabled=False):
        end = await _GRAPH.ainvoke(start, context=_Means(tenant_id, source, model, limits))
    finding: str | None = end["finding"]
    return finding


async def _search(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    """With the report's own words, because the model's alone found fewer of the right files."""
    means = runtime.context
    words = await means.model.write(
        SEARCH_INSTRUCTIONS, f"Report:\n{state['report']}", means.limits.explanation_max_tokens
    )
    search_words = f"{words}\n{state['report']}"
    found_files = await means.source.find_code_files(
        means.tenant_id, search_words, means.limits.max_files
    )
    if found_files is None:
        return {"finding": None}
    return {"search_words": search_words, "found_files": found_files}


async def _open_files(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    means = runtime.context
    code_by_name = {
        file_name: await means.source.read_code_file(
            means.tenant_id, file_name, state["search_words"], means.limits.file_max_characters
        )
        for file_name in state["found_files"]
    }
    return {"code_by_name": code_by_name}


async def _review(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    verdict = await runtime.context.model.choose(
        READ_INSTRUCTIONS, _ask_about_code(state, REVIEW_QUESTION), [IS_EXPLAINED, IS_NOT_EXPLAINED]
    )
    return {"is_explained": verdict == IS_EXPLAINED}


async def _explain(state: _Progress, *, runtime: Runtime[_Means]) -> dict[str, Any]:
    means = runtime.context
    answer = await means.model.write(
        READ_INSTRUCTIONS,
        _ask_about_code(state, EXPLAIN_QUESTION),
        means.limits.explanation_max_tokens,
    )
    explanation = answer.strip()
    if not explanation:
        raise RetryableError(ReasonCode.MODEL_ANSWER_UNUSABLE)
    file_names = ", ".join(state["code_by_name"])
    return {"finding": FROM_CODE_FINDING.format(explanation=explanation, file_names=file_names)}


def _after_searching(state: _Progress) -> str:
    return _OPEN if state["found_files"] else END


def _after_reviewing(state: _Progress) -> str:
    return _EXPLAIN if state["is_explained"] else END


def _ask_about_code(state: _Progress, question: str) -> str:
    """The question comes last, right after the report."""
    files = [f"File {name}:\n{code}" for name, code in state["code_by_name"].items()]
    return "\n\n".join([*files, f"Report:\n{state['report']}", question])


def _build_graph() -> CompiledStateGraph[_Progress, _Means, _Progress, _Progress]:
    graph = StateGraph(_Progress, context_schema=_Means)
    graph.add_node(_SEARCH, _search)
    graph.add_node(_OPEN, _open_files)
    graph.add_node(_REVIEW, _review)
    graph.add_node(_EXPLAIN, _explain)
    graph.add_edge(START, _SEARCH)
    graph.add_conditional_edges(_SEARCH, _after_searching, [_OPEN, END])
    graph.add_edge(_OPEN, _REVIEW)
    graph.add_conditional_edges(_REVIEW, _after_reviewing, [_EXPLAIN, END])
    graph.add_edge(_EXPLAIN, END)
    return graph.compile()


_GRAPH = _build_graph()
