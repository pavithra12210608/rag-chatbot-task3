"""
Test setup: SQLite instead of MySQL, a temporary ChromaDB folder,
fake embeddings and a fake Gemini, so tests run without any servers
or API keys.
"""

import hashlib
import os
import sys
import tempfile
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_TMP = Path(tempfile.mkdtemp(prefix="rag-task3-tests-"))

os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{(_TMP / 'test.db').as_posix()}",
        "REDIS_URL": "redis://localhost:6399/0",
        # Also pin the Celery settings: otherwise a developer's real .env
        # (CELERY_BROKER_URL / CELERY_RESULT_BACKEND) could be picked up.
        "CELERY_BROKER_URL": "redis://localhost:6399/0",
        "CELERY_RESULT_BACKEND": "redis://localhost:6399/0",
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PASSWORD": "",
        "JWT_SECRET_KEY": "test-secret-key-that-is-long-enough-123456",
        "HEALTH_USERNAME": "health",
        "HEALTH_PASSWORD": "health-pass",
        "GEMINI_API_KEY": "test-key",
        "UPLOAD_DIR": str(_TMP / "uploads"),
        "PROFILE_PICTURE_DIR": str(_TMP / "pictures"),
        "CHROMA_PERSIST_DIRECTORY": str(_TMP / "chroma"),
        "VECTOR_STORE": "chroma",
        "MAX_UPLOAD_SIZE_MB": "1",
    }
)


def fake_embeddings(texts: list[str]) -> list[list[float]]:
    """Deterministic 16-dimension vectors built from word hashes."""
    vectors = []

    for text in texts:
        vector = [0.0] * 16

        for word in text.lower().split():
            digest = hashlib.md5(word.encode()).digest()
            vector[digest[0] % 16] += 1.0

        norm = sum(v * v for v in vector) ** 0.5 or 1.0
        vectors.append([v / norm for v in vector])

    return vectors


@pytest.fixture(autouse=True)
def _patch_heavy_services(monkeypatch):
    import app.services.embeddings as embeddings
    import app.services.rag as rag
    import app.workers.tasks as tasks

    monkeypatch.setattr(embeddings, "generate_embeddings", fake_embeddings)
    monkeypatch.setattr(rag, "generate_embeddings", fake_embeddings)
    monkeypatch.setattr(tasks, "generate_embeddings", fake_embeddings)


def assert_isolated_test_database(engine) -> None:
    """Fail-safe: refuse to drop/create tables outside the temp test folder.

    Only a SQLite file located inside ``_TMP`` is accepted. Anything else
    (MySQL, a path elsewhere, an in-memory DB that was not configured here)
    aborts the test run before any DDL is executed.
    """
    if engine.url.get_backend_name() != "sqlite":
        raise pytest.UsageError(
            f"Refusing to run destructive test DDL on a non-SQLite database "
            f"(backend={engine.url.get_backend_name()!r})."
        )

    database = engine.url.database
    if not database:
        raise pytest.UsageError("Refusing to use an unnamed SQLite database.")

    resolved = Path(database).resolve()
    temp_root = _TMP.resolve()

    if temp_root not in resolved.parents:
        raise pytest.UsageError(
            "Refusing to run destructive test DDL: SQLite file is outside the "
            "test temp directory."
        )


@pytest.fixture()
def db_tables():
    from app.core.database import engine
    from app.models import Base

    assert_isolated_test_database(engine)

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client(db_tables, monkeypatch):
    from fastapi.testclient import TestClient

    import app.api.documents as documents
    from app.main import app

    queued: list[int] = []
    monkeypatch.setattr(documents, "_queue_processing", queued.append)

    with TestClient(app) as test_client:
        test_client.queued = queued
        yield test_client


def register_and_login(client, email: str) -> dict:
    password = "password123"

    response = client.post(
        "/auth/register",
        json={"name": "Tester", "email": email, "password": password},
    )
    assert response.status_code == 201, response.text

    response = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200, response.text

    return {"Authorization": f"Bearer {response.json()['access_token']}"}
