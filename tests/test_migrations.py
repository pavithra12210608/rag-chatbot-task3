"""
Alembic migrations create the same schema as the SQLAlchemy models.
"""

import os
import subprocess
import sys

from sqlalchemy import create_engine, inspect

from tests.conftest import ROOT


def run_alembic(database_url: str, *args: str) -> None:
    env = dict(os.environ, DATABASE_URL=database_url)
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=ROOT,
        env=env,
        check=True,
        timeout=300,
    )


def test_upgrade_head_creates_all_tables_and_downgrade_works(tmp_path):
    url = f"sqlite:///{(tmp_path / 'migrations.db').as_posix()}"

    run_alembic(url, "upgrade", "head")

    inspector = inspect(create_engine(url))
    tables = set(inspector.get_table_names())
    assert {"users", "documents", "chat_sessions", "chat_messages"} <= tables

    columns = {c["name"] for c in inspector.get_columns("documents")}
    assert {"error_message", "processed_at", "status"} <= columns

    # Head is now 0003 (processing_started_at). One step back removes only it.
    run_alembic(url, "downgrade", "0002")
    columns = {c["name"] for c in inspect(create_engine(url)).get_columns("documents")}
    assert "processing_started_at" not in columns
    assert "error_message" in columns

    # Stepping back to 0001 removes the Task 3 columns from migration 0002.
    run_alembic(url, "downgrade", "0001")
    columns = {c["name"] for c in inspect(create_engine(url)).get_columns("documents")}
    assert "error_message" not in columns

    run_alembic(url, "upgrade", "head")


def test_models_match_migrations(tmp_path):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.models import Base

    url = f"sqlite:///{(tmp_path / 'compare.db').as_posix()}"
    run_alembic(url, "upgrade", "head")

    with create_engine(url).connect() as connection:
        context = MigrationContext.configure(connection)
        diff = compare_metadata(context, Base.metadata)

    assert diff == []


LEGACY_TASK2_SCHEMA = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    profile_picture_path VARCHAR(500),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE TABLE documents (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    filename VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    status VARCHAR(50) DEFAULT 'uploaded',
    uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX ix_documents_user_id ON documents (user_id);
CREATE TABLE chat_sessions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    document_id INTEGER NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    title VARCHAR(255) DEFAULT 'New Chat',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE chat_messages (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO users (id, name, email, password_hash) VALUES (1, 'Old', 'old@example.com', 'hash');
INSERT INTO documents (id, user_id, filename, file_path, status)
    VALUES (1, 1, 'legacy.txt', 'data/uploads/legacy.txt', 'uploaded');
"""


def test_upgrade_adopts_existing_task2_schema_without_data_loss(tmp_path):
    """A Task 2 database has tables but no alembic_version table.

    `alembic upgrade head` must adopt those tables (not fail with
    'table already exists') and must leave existing rows untouched.
    """
    from sqlalchemy import text

    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    engine = create_engine(url)
    with engine.begin() as connection:
        for statement in LEGACY_TASK2_SCHEMA.split(";"):
            if statement.strip():
                connection.execute(text(statement))
    engine.dispose()

    run_alembic(url, "upgrade", "head")

    engine = create_engine(url)
    inspector = inspect(engine)

    assert {"users", "documents", "chat_sessions", "chat_messages"} <= set(
        inspector.get_table_names()
    )

    document_columns = {c["name"] for c in inspector.get_columns("documents")}
    assert {"error_message", "processed_at", "processing_started_at"} <= document_columns

    # Missing indexes were created, existing ones were not duplicated.
    user_indexes = [i["name"] for i in inspector.get_indexes("users")]
    assert user_indexes.count("ix_users_email") == 1
    assert "ix_users_id" in user_indexes

    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT id, filename, status FROM documents")
        ).all()
    engine.dispose()

    # The legacy row is kept as-is. Mapping old status values to the new
    # lifecycle is a separate, explicitly approved step.
    assert [tuple(row) for row in rows] == [(1, "legacy.txt", "uploaded")]
