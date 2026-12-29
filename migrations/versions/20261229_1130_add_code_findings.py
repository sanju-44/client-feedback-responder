"""What the client's code says about an issue

Revision ID: 8e2a94c7b150
Revises: 'c41f6e83d7b2'
Created: 2026-12-29 11:30:12.402177
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8e2a94c7b150"
down_revision: str | None = "c41f6e83d7b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column(
            "needs_code_check", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )
    op.add_column("messages", sa.Column("code_finding", sa.String(), nullable=True))
    op.create_index(
        "ix_messages_created_at",
        "messages",
        ["created_at"],
        postgresql_where=sa.text("needs_code_check"),
    )


def downgrade() -> None:
    op.drop_index("ix_messages_created_at", table_name="messages")
    op.drop_column("messages", "code_finding")
    op.drop_column("messages", "needs_code_check")
