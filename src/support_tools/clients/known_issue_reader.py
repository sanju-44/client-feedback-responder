"""Reads known issues from Postgres, with a login that can read nothing else."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from group_support_bot.shared.contracts import KnownIssue

# Those that share the most words with the message come first. The others follow, because the same
# problem can be told in other words: the model decides, not the word count.
_FIND = text(
    """
    SELECT known_issue_id, problem, solution
    FROM known_issues
    WHERE tenant_id = :tenant_id
    ORDER BY (
        SELECT count(*)
        FROM unnest(to_tsvector('english', problem)) AS of_problem (lexeme, positions, weights)
        JOIN unnest(to_tsvector('english', :message)) AS of_message (lexeme, positions, weights)
            USING (lexeme)
    ) DESC, known_issue_id
    LIMIT :limit
    """
)


class KnownIssueReader:
    def __init__(self, engine: AsyncEngine, limit: int) -> None:
        self._engine = engine
        self._limit = limit

    async def find(self, tenant_id: str, message: str) -> list[KnownIssue]:
        """The client's known issues, the likeliest first."""
        async with self._engine.connect() as connection:
            rows = await connection.execute(
                _FIND, {"tenant_id": tenant_id, "message": message, "limit": self._limit}
            )
            return [KnownIssue.model_validate(row, from_attributes=True) for row in rows]


def create_reader(database_url: str, limit: int, timeout_seconds: float) -> KnownIssueReader:
    """A reader whose every wait for the database is limited."""
    engine = create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_timeout=timeout_seconds,
        connect_args={"timeout": timeout_seconds, "command_timeout": timeout_seconds},
    )
    return KnownIssueReader(engine, limit)
