"""What the image of a message shows, in the model's words

Revision ID: 5b7d0c2e9a41
Revises: '0f34c6961716'
Created: 2026-12-28 23:26:08.104233
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5b7d0c2e9a41"
down_revision: str | None = "0f34c6961716"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("image_description", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "image_description")
