"""Known issues, and which one a message was answered with

Revision ID: 127ae5ad0c3d
Revises: '9fbbf459fae4'
Created: 2026-12-28 19:46:43.748227
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "127ae5ad0c3d"
down_revision: str | None = "9fbbf459fae4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "known_issues",
        sa.Column("tenant_id", sa.String(), nullable=False),
        sa.Column("known_issue_id", sa.String(), nullable=False),
        sa.Column("problem", sa.String(), nullable=False),
        sa.Column("solution", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.tenant_id"], name=op.f("fk_known_issues_tenant_id")
        ),
        sa.PrimaryKeyConstraint("tenant_id", "known_issue_id", name=op.f("pk_known_issues")),
    )
    op.add_column("messages", sa.Column("known_issue_id", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "known_issue_id")
    op.drop_table("known_issues")
