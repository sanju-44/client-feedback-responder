"""Replaces a client's known issues with those in a file:
`python -m group_support_bot.app.load_known_issues <file>`.
"""

import asyncio
import sys
from pathlib import Path

from pydantic import BaseModel

from group_support_bot.app.main import load_settings_or_exit
from group_support_bot.app.wiring import close_connections, get_known_issue_repository
from group_support_bot.shared.contracts import KnownIssue


class KnownIssueFile(BaseModel):
    """The client must exist: load its group first."""

    tenant_id: str
    known_issues: list[KnownIssue]


async def load_known_issues(path: Path) -> None:
    """The client's list becomes exactly the one in the file."""
    issue_file = KnownIssueFile.model_validate_json(path.read_text(encoding="utf-8"))
    try:
        await get_known_issue_repository().replace_all(
            issue_file.tenant_id, issue_file.known_issues
        )
    finally:
        await close_connections()


if __name__ == "__main__":
    load_settings_or_exit()
    asyncio.run(load_known_issues(Path(sys.argv[1])))
