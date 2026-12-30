"""add error_message and processed_at to documents

Task 3 background processing: documents now start as "pending" and record
when processing finished and why it failed.

Idempotent: a column that already exists (for example, added by hand on a
Task 2 database) is skipped instead of failing the upgrade. No row is changed
except the default value of new inserts.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-24 10:05:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import context, op


# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_columns() -> set[str]:
    if context.is_offline_mode():
        return set()

    inspector = sa.inspect(op.get_bind())
    return {column["name"] for column in inspector.get_columns("documents")}


def upgrade() -> None:
    existing = _existing_columns()

    # batch_alter_table runs plain ALTER TABLE on MySQL and also works on
    # SQLite (used by the automated tests).
    with op.batch_alter_table("documents") as batch_op:
        if "error_message" not in existing:
            batch_op.add_column(
                sa.Column("error_message", sa.Text(), nullable=True)
            )
        if "processed_at" not in existing:
            batch_op.add_column(
                sa.Column("processed_at", sa.DateTime(), nullable=True)
            )
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=50),
            existing_nullable=True,
            server_default="pending",
        )


def downgrade() -> None:
    existing = _existing_columns()

    with op.batch_alter_table("documents") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=50),
            existing_nullable=True,
            server_default="uploaded",
        )
        if "processed_at" in existing:
            batch_op.drop_column("processed_at")
        if "error_message" in existing:
            batch_op.drop_column("error_message")
