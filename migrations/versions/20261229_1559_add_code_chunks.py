"""The words of each client's code, for the search in it

Revision ID: db151a9ca74e
Revises: '8e2a94c7b150'
Created: 2026-12-29 15:59:30.154603
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "db151a9ca74e"
down_revision: str | None = "8e2a94c7b150"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "code_chunks",
        sa.Column("tenant_id", sa.String(), nullable=False),
        sa.Column("file_name", sa.String(), nullable=False),
        sa.Column("chunk_number", sa.Integer(), nullable=False),
        sa.Column("words", sa.ARRAY(sa.String()), nullable=False),
        sa.Column("name_words", sa.ARRAY(sa.String()), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.tenant_id"], name=op.f("fk_code_chunks_tenant_id")
        ),
        sa.PrimaryKeyConstraint(
            "tenant_id", "file_name", "chunk_number", name=op.f("pk_code_chunks")
        ),
    )
    op.create_index(op.f("ix_code_chunks_words"), "code_chunks", ["words"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_index(op.f("ix_code_chunks_words"), table_name="code_chunks", postgresql_using="gin")
    op.drop_table("code_chunks")
