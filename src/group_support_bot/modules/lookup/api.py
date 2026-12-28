"""Finds a known issue, with its solution, that matches a reported one."""

from collections.abc import Mapping

from group_support_bot.domain.lookup_rules import MATCH_INSTRUCTIONS, NO_MATCH
from group_support_bot.shared.contracts import KnownIssue
from group_support_bot.shared.ports import KnownIssueSource, LanguageModel


async def find_known_issue(
    tenant_id: str, text: str, source: KnownIssueSource, model: LanguageModel
) -> KnownIssue | None:
    """The known issue the model picks for the text, or None. The model never writes a solution."""
    candidates = await source.find_known_issues(tenant_id, text)
    if not candidates:
        return None
    issue_by_number = {str(number): issue for number, issue in enumerate(candidates, start=1)}
    choice = await model.choose(
        MATCH_INSTRUCTIONS, _question(text, issue_by_number), [*issue_by_number, NO_MATCH]
    )
    return issue_by_number.get(choice)


def _question(text: str, issue_by_number: Mapping[str, KnownIssue]) -> str:
    known_issues = "\n".join(
        f"{number}. {issue.problem}" for number, issue in issue_by_number.items()
    )
    return f"Report:\n{text}\n\nKnown issues:\n{known_issues}"
