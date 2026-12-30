"""initial tables (users, documents, chat_sessions, chat_messages)

Creates the schema that Task 2 used to create by hand.

Revision ID: 0001
Revises:
Create Date: 2026-12-24 10:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ----------------------------------------------------------------------
# Idempotency helpers.
#
# Task 2 databases were created by hand and have NO alembic_version table.
# Running this revision unconditionally would fail with "table already
# exists". The helpers below adopt tables/indexes that already exist and
# create only the missing ones, so `alembic upgrade head` is safe on both a
# fresh database and an existing Task 2 database. Existing rows are never
# touched.
# ----------------------------------------------------------------------


def _inspector():
    from alembic import context

    if context.is_offline_mode():
        return None  # offline SQL generation: assume nothing exists

    return sa.inspect(op.get_bind())


def _table_exists(name: str) -> bool:
    inspector = _inspector()
    return inspector is not None and name in inspector.get_table_names()


def _index_exists(table: str, index: str) -> bool:
    inspector = _inspector()
    if inspector is None or not _table_exists(table):
        return False
    return any(i["name"] == index for i in inspector.get_indexes(table))


def _create_index_if_missing(index, table, columns, unique=False) -> None:
    if not _index_exists(table, index):
        op.create_index(index, table, columns, unique=unique)


def upgrade() -> None:
    if not _table_exists("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column(
                "profile_picture_path", sa.String(length=500), nullable=True
            ),
            sa.Column(
                "created_at", sa.DateTime(), server_default=sa.func.now()
            ),
            sa.Column(
                "updated_at", sa.DateTime(), server_default=sa.func.now()
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("ix_users_id", "users", ["id"], unique=False)
    _create_index_if_missing("ix_users_email", "users", ["email"], unique=True)

    if not _table_exists("documents"):
        op.create_table(
            "documents",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("filename", sa.String(length=255), nullable=False),
            sa.Column("file_path", sa.String(length=500), nullable=False),
            sa.Column(
                "status", sa.String(length=50), server_default="uploaded"
            ),
            sa.Column(
                "uploaded_at", sa.DateTime(), server_default=sa.func.now()
            ),
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("ix_documents_id", "documents", ["id"], unique=False)
    _create_index_if_missing("ix_documents_user_id", "documents", ["user_id"], unique=False)

    if not _table_exists("chat_sessions"):
        op.create_table(
            "chat_sessions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("document_id", sa.Integer(), nullable=False),
            sa.Column(
                "title", sa.String(length=255), server_default="New Chat"
            ),
            sa.Column(
                "created_at", sa.DateTime(), server_default=sa.func.now()
            ),
            sa.Column(
                "updated_at", sa.DateTime(), server_default=sa.func.now()
            ),
            sa.ForeignKeyConstraint(
                ["document_id"], ["documents.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("ix_chat_sessions_id", "chat_sessions", ["id"], unique=False)
    _create_index_if_missing("ix_chat_sessions_user_id", "chat_sessions", ["user_id"], unique=False)
    _create_index_if_missing("ix_chat_sessions_document_id", "chat_sessions", ["document_id"], unique=False)

    if not _table_exists("chat_messages"):
        op.create_table(
            "chat_messages",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("session_id", sa.Integer(), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column(
                "created_at", sa.DateTime(), server_default=sa.func.now()
            ),
            sa.ForeignKeyConstraint(
                ["session_id"], ["chat_sessions.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("ix_chat_messages_id", "chat_messages", ["id"], unique=False)
    _create_index_if_missing("ix_chat_messages_session_id", "chat_messages", ["session_id"], unique=False)


def downgrade() -> None:
    op.drop_index(
        op.f("ix_chat_messages_session_id"), table_name="chat_messages"
    )
    op.drop_index(op.f("ix_chat_messages_id"), table_name="chat_messages")
    op.drop_table("chat_messages")

    op.drop_index(
        op.f("ix_chat_sessions_document_id"), table_name="chat_sessions"
    )
    op.drop_index(
        op.f("ix_chat_sessions_user_id"), table_name="chat_sessions"
    )
    op.drop_index(op.f("ix_chat_sessions_id"), table_name="chat_sessions")
    op.drop_table("chat_sessions")

    op.drop_index(op.f("ix_documents_user_id"), table_name="documents")
    op.drop_index(op.f("ix_documents_id"), table_name="documents")
    op.drop_table("documents")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_table("users")
