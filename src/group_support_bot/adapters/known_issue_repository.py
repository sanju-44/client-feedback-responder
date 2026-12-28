"""Known issues in Postgres: the writing side. The MCP server reads them."""

from collections.abc import Sequence

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine

from group_support_bot.adapters.db.models import KnownIssueRow
from group_support_bot.adapters.db.session import open_transaction
from group_support_bot.shared.contracts import KnownIssue


class KnownIssueRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def replace_all(self, tenant_id: str, known_issues: Sequence[KnownIssue]) -> None:
        """Makes the client's list exactly the one given."""
        async with open_transaction(self._engine) as session:
            await session.execute(delete(KnownIssueRow).where(KnownIssueRow.tenant_id == tenant_id))
            session.add_all(
                KnownIssueRow(tenant_id=tenant_id, **known_issue.model_dump())
                for known_issue in known_issues
            )
