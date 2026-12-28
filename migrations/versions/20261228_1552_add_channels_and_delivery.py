"""Where a group comes from, and what became of each reply

Revision ID: 9fbbf459fae4
Revises: '512e951a917d'
Created: 2026-12-28 15:52:02.913223
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9fbbf459fae4"
down_revision: str | None = "512e951a917d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("delivery_status", sa.String(), nullable=True))
    op.add_column("groups", sa.Column("channel", sa.String(), nullable=True))
    op.add_column("groups", sa.Column("channel_group_id", sa.String(), nullable=True))
    # Until now every group was simulated, and every reply was visible as soon as it was saved.
    op.execute("UPDATE groups SET channel = 'simulator', channel_group_id = group_id")
    op.execute("UPDATE messages SET delivery_status = 'sent' WHERE is_from_bot")
    op.alter_column("groups", "channel", nullable=False)
    op.alter_column("groups", "channel_group_id", nullable=False)
    op.create_unique_constraint(
        op.f("uq_groups_channel_channel_group_id"), "groups", ["channel", "channel_group_id"]
    )
    op.create_index(
        op.f("ix_messages_delivery_status_created_at"),
        "messages",
        ["delivery_status", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_messages_delivery_status_created_at"), table_name="messages")
    op.drop_column("messages", "delivery_status")
    op.drop_constraint(op.f("uq_groups_channel_channel_group_id"), "groups", type_="unique")
    op.drop_column("groups", "channel_group_id")
    op.drop_column("groups", "channel")
