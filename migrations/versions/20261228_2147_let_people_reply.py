"""People can answer a message as often as they like, the bot still only once

Revision ID: e61db2ee6971
Revises: '127ae5ad0c3d'
Created: 2026-12-28 21:47:54.847450
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e61db2ee6971"
down_revision: str | None = "127ae5ad0c3d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(op.f("uq_messages_reply_to_message_id"), "messages", type_="unique")
    op.create_index(
        op.f("ix_messages_reply_to_message_id"),
        "messages",
        ["reply_to_message_id"],
        unique=True,
        postgresql_where=sa.text("is_from_bot"),
    )


def downgrade() -> None:
    # Before this change only the bot could answer a message, so people's answers lose their link.
    op.execute("UPDATE messages SET reply_to_message_id = NULL WHERE NOT is_from_bot")
    op.drop_index(
        op.f("ix_messages_reply_to_message_id"),
        table_name="messages",
        postgresql_where=sa.text("is_from_bot"),
    )
    op.create_unique_constraint(
        op.f("uq_messages_reply_to_message_id"),
        "messages",
        ["reply_to_message_id"],
    )
