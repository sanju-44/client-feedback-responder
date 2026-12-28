"""Which issues are solved

Revision ID: c41f6e83d7b2
Revises: '5b7d0c2e9a41'
Created: 2026-12-28 23:35:43.618284
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c41f6e83d7b2"
down_revision: str | None = "5b7d0c2e9a41"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column("is_solved", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("messages", "is_solved")
