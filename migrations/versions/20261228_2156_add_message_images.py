"""The image of a message, in a table of its own

Revision ID: 0f34c6961716
Revises: 'e61db2ee6971'
Created: 2026-12-28 21:56:37.507416
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0f34c6961716"
down_revision: str | None = "e61db2ee6971"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "message_images",
        sa.Column("message_id", sa.String(), nullable=False),
        sa.Column("tenant_id", sa.String(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.ForeignKeyConstraint(
            ["message_id"], ["messages.message_id"], name=op.f("fk_message_images_message_id")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.tenant_id"], name=op.f("fk_message_images_tenant_id")
        ),
        sa.PrimaryKeyConstraint("message_id", name=op.f("pk_message_images")),
    )
    op.add_column(
        "messages",
        sa.Column("has_image", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("messages", "has_image")
    op.drop_table("message_images")
