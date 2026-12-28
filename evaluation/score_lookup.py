"""Scores how the model matches reports with the demo's known issues. Part of `make evaluate`.

Half of the reports only look like a known issue. A wrong match sends a client a wrong solution, so
look at those first.
"""

import asyncio
import sys
from pathlib import Path

from scoring import ShownTexts, score

from group_support_bot.app.load_known_issues import KnownIssueFile
from group_support_bot.app.wiring import get_language_model
from group_support_bot.domain.lookup_rules import NO_MATCH
from group_support_bot.modules.lookup.api import find_known_issue
from group_support_bot.shared.contracts import KnownIssue

DEMO_FILE = Path(__file__).parents[1] / "deploy/local/demo-known-issues.json"


class DemoSource:
    """The whole demo list, as the MCP server would return it."""

    async def find_known_issues(self, tenant_id: str, text: str) -> list[KnownIssue]:
        return KnownIssueFile.model_validate_json(
            DEMO_FILE.read_text(encoding="utf-8")
        ).known_issues


async def known_issue_of(texts: ShownTexts) -> str:
    known_issue = await find_known_issue(
        "ten_demo", texts.alone, texts.to_match, DemoSource(), get_language_model()
    )
    return NO_MATCH if known_issue is None else known_issue.known_issue_id


if __name__ == "__main__":
    cases_file = Path(__file__).with_name("known_issue_reports.json")
    sys.exit(0 if asyncio.run(score(cases_file, known_issue_of)) else 1)
