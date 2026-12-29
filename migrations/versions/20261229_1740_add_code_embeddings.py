"""The meaning of each piece of a client's code, for the search in it

Needs a Postgres that has pgvector. `make code-index` fills the new columns.

Revision ID: 5d0c7be41f92
Revises: 'db151a9ca74e'
Created: 2026-12-29 17:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "5d0c7be41f92"
down_revision: str | None = "db151a9ca74e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The local stack changes to another Postgres image here, which sorts text in another order. An
# index in the old order would miss rows, so each one is built again.
_TABLES = (
    "tenants",
    "groups",
    "group_members",
    "known_issues",
    "messages",
    "message_images",
    "code_chunks",
)


def upgrade() -> None:
    for table in _TABLES:
        op.execute(f"REINDEX TABLE {table}")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column("code_chunks", sa.Column("content_hash", sa.String(), nullable=True))
    op.add_column("code_chunks", sa.Column("embedding", Vector(768), nullable=True))


def downgrade() -> None:
    op.drop_column("code_chunks", "embedding")
    op.drop_column("code_chunks", "content_hash")
    op.execute("DROP EXTENSION IF EXISTS vector")
