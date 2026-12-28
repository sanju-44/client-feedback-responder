"""Finds a known issue, with its solution, that matches a reported one."""

from collections.abc import Mapping

from group_support_bot.domain.lookup_rules import MATCH_INSTRUCTIONS, NO_MATCH
from group_support_bot.shared.contracts import KnownIssue
from group_support_bot.shared.ports import KnownIssueSource, LanguageModel


async def find_known_issue(
    tenant_id: str,
    text: str,
    thread_text: str,
    source: KnownIssueSource,
    model: LanguageModel,
) -> KnownIssue | None:
    """The known issue the model picks for a message, or None. The model never writes a solution.

    A message that answers another is matched together with the messages above it: "it stays
    blank" can be about anything. They may also be about something else, as in "that works now,
    but the export is empty", so what the message matches on its own wins. Any other message has
    the same text twice.
    """
    match_in_thread = await _match(tenant_id, thread_text, source, model)
    if match_in_thread is None or thread_text == text:
        return match_in_thread
    return await _match(tenant_id, text, source, model) or match_in_thread


async def _match(
    tenant_id: str, text: str, source: KnownIssueSource, model: LanguageModel
) -> KnownIssue | None:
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
