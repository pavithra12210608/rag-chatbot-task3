"""add processing_started_at to documents

Lets a worker claim a document atomically and lets a later worker take over a
claim that was abandoned (worker crashed). Nullable and additive: existing
rows are unaffected.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-28 10:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("documents") as batch_op:
        batch_op.add_column(
            sa.Column("processing_started_at", sa.DateTime(), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("documents") as batch_op:
        batch_op.drop_column("processing_started_at")
