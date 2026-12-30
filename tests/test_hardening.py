"""Tests for the Task 3 hardening fixes.

Everything runs against the isolated temporary SQLite database set up in
tests/conftest.py. No MySQL, Redis, PostgreSQL, or Gemini is contacted.
"""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tests.conftest import _TMP, assert_isolated_test_database, register_and_login
from tests.test_task3 import process, upload


# ----------------------------------------------------------------------
# Test database isolation
# ----------------------------------------------------------------------


class _FakeURL:
    def __init__(self, backend, database):
        self._backend = backend
        self.database = database

    def get_backend_name(self):
        return self._backend


class _FakeEngine:
    def __init__(self, backend, database):
        self.url = _FakeURL(backend, database)


def test_isolation_guard_accepts_only_temp_sqlite():
    assert_isolated_test_database(_FakeEngine("sqlite", str(_TMP / "ok.db")))

    refused = [
        _FakeEngine("mysql", "rag_chatbot_db"),
        _FakeEngine("sqlite", "/home/someone/real.db"),
        _FakeEngine("sqlite", ""),
        # Same name prefix as the temp folder, but a different directory.
        _FakeEngine("sqlite", str(_TMP.parent / (_TMP.name + "-evil") / "x.db")),
    ]
    for engine in refused:
        with pytest.raises(pytest.UsageError):
            assert_isolated_test_database(engine)


def test_app_engine_is_the_temp_database():
    from app.core.database import engine

    # The real engine the app and fixtures use must point into the temp folder.
    assert_isolated_test_database(engine)


# ----------------------------------------------------------------------
# Worker: atomic claim, duplicate delivery, stale takeover, ownership
# ----------------------------------------------------------------------


def _utc_now_naive():
    from app.workers.tasks import _utc_now

    return _utc_now()


def _set_document(document_id, **values):
    from app.core.database import SessionLocal
    from app.models import Document

    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        for name, value in values.items():
            setattr(document, name, value)
        db.commit()
    finally:
        db.close()


def _get_document(document_id):
    from app.core.database import SessionLocal
    from app.models import Document

    db = SessionLocal()
    try:
        return db.get(Document, document_id)
    finally:
        db.close()


def _spy_deletes(monkeypatch):
    import app.workers.tasks as tasks

    deleted = []
    monkeypatch.setattr(tasks, "delete_document_chunks", deleted.append)
    return deleted


def test_duplicate_delivery_is_skipped_while_another_worker_owns_document(client, monkeypatch):
    headers = register_and_login(client, "dup@example.com")
    document_id = upload(client, headers).json()["document_id"]
    _set_document(
        document_id,
        status="processing",
        processing_started_at=_utc_now_naive(),
    )
    deleted = _spy_deletes(monkeypatch)

    result = process(document_id)

    assert result["status"] == "skipped"
    assert deleted == []
    assert _get_document(document_id).status == "processing"


def test_abandoned_claim_is_taken_over(client):
    headers = register_and_login(client, "stale@example.com")
    document_id = upload(client, headers).json()["document_id"]
    _set_document(
        document_id,
        status="processing",
        processing_started_at=_utc_now_naive() - timedelta(hours=3),
    )

    result = process(document_id)

    assert result["status"] == "completed"
    assert _get_document(document_id).status == "completed"


def test_completed_document_is_not_reprocessed(client, monkeypatch):
    headers = register_and_login(client, "done@example.com")
    document_id = upload(client, headers).json()["document_id"]
    assert process(document_id)["status"] == "completed"

    deleted = _spy_deletes(monkeypatch)
    result = process(document_id)

    assert result["status"] == "completed"
    assert deleted == []


def test_superseded_worker_does_not_overwrite_new_owner(client, monkeypatch):
    import app.workers.tasks as tasks

    headers = register_and_login(client, "super@example.com")
    document_id = upload(client, headers).json()["document_id"]

    new_owner_token = datetime(2020, 1, 1, 12, 0, 0)

    def pipeline_then_lose_claim(document):
        # Simulate another worker taking over the stale claim mid-run.
        _set_document(document.id, processing_started_at=new_owner_token)
        return 3

    monkeypatch.setattr(tasks, "run_document_pipeline", pipeline_then_lose_claim)

    result = process(document_id)

    assert result["status"] == "superseded"
    stored = _get_document(document_id)
    assert stored.status == "processing"
    assert stored.processing_started_at == new_owner_token


def test_worker_that_lost_claim_does_not_delete_vectors_or_mark_failed(client, monkeypatch):
    import app.workers.tasks as tasks

    headers = register_and_login(client, "lost@example.com")
    document_id = upload(client, headers).json()["document_id"]

    new_owner_token = datetime(2020, 1, 1, 12, 0, 0)

    def fail_after_losing_claim(document):
        _set_document(document.id, processing_started_at=new_owner_token)
        raise ValueError("boom")

    monkeypatch.setattr(tasks, "run_document_pipeline", fail_after_losing_claim)
    deleted = _spy_deletes(monkeypatch)

    result = process(document_id)

    assert result["status"] == "failed"
    assert deleted == [], "a stale worker must not delete the new owner's vectors"
    stored = _get_document(document_id)
    assert stored.status == "processing"
    assert stored.processing_started_at == new_owner_token


def test_owner_failure_cleans_its_own_vectors_and_records_message(client, monkeypatch):
    import app.workers.tasks as tasks

    headers = register_and_login(client, "owner-fail@example.com")
    document_id = upload(client, headers).json()["document_id"]

    def failing_pipeline(document):
        raise ValueError("embedding model crashed")

    monkeypatch.setattr(tasks, "run_document_pipeline", failing_pipeline)
    deleted = _spy_deletes(monkeypatch)

    result = process(document_id)

    assert result["status"] == "failed"
    assert deleted == [document_id]
    stored = _get_document(document_id)
    assert stored.status == "failed"
    assert "embedding model crashed" in stored.error_message


# ----------------------------------------------------------------------
# pgvector: both user_id and document_id are always filtered
# ----------------------------------------------------------------------


class _RecordingCursor:
    def __init__(self, sink):
        self.sink = sink

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.sink["sql"] = " ".join(sql.split())
        self.sink["params"] = params

    def fetchall(self):
        return []


class _RecordingConnection:
    def __init__(self, sink):
        self.sink = sink
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return _RecordingCursor(self.sink)

    def commit(self):
        self.committed = True


def test_pgvector_query_filters_by_user_and_document(monkeypatch):
    import app.services.pgvector_store as pgvector

    sink = {}
    monkeypatch.setattr(pgvector, "get_connection", lambda: _RecordingConnection(sink))

    assert pgvector.query_chunks([0.1] * 384, user_id=7, document_id=42, top_k=3) == []

    assert "document_id = %s" in sink["sql"]
    assert "user_id = %s" in sink["sql"]
    # Parameter order: question, document_id, user_id, question, top_k
    assert sink["params"][1] == 42
    assert sink["params"][2] == 7


def test_pgvector_store_writes_user_id(monkeypatch):
    import app.services.pgvector_store as pgvector

    sink = {}
    monkeypatch.setattr(pgvector, "get_connection", lambda: _RecordingConnection(sink))

    stored = pgvector.store_chunks(
        document_id=42,
        user_id=7,
        filename="policy.txt",
        chunks=[{"text": "hello", "page": None}],
        embeddings=[[0.0] * 384],
    )

    assert stored == 1
    assert sink["params"][0] == 42
    assert sink["params"][1] == 7


# ----------------------------------------------------------------------
# Profile pictures: real image content and replacement cleanup
# ----------------------------------------------------------------------


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 64
JPEG_BYTES = b"\xff\xd8\xff" + b"0" * 64
WEBP_BYTES = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"0" * 64


def _upload_picture(client, headers, content, content_type):
    return client.post(
        "/auth/me/profile-picture",
        headers=headers,
        files={"file": ("picture", content, content_type)},
    )


def test_profile_picture_rejects_content_that_is_not_an_image(client):
    headers = register_and_login(client, "pic-fake@example.com")

    response = _upload_picture(client, headers, b"<html>not an image</html>", "image/png")

    assert response.status_code == 400


def test_profile_picture_rejects_type_that_does_not_match_bytes(client):
    headers = register_and_login(client, "pic-mismatch@example.com")

    response = _upload_picture(client, headers, PNG_BYTES, "image/jpeg")

    assert response.status_code == 400


def test_profile_picture_accepts_real_signatures_and_removes_replaced_file(client):
    headers = register_and_login(client, "pic@example.com")

    first = _upload_picture(client, headers, PNG_BYTES, "image/png")
    assert first.status_code == 200, first.text
    old_path = Path(first.json()["profile_picture_path"])
    assert old_path.exists()

    second = _upload_picture(client, headers, JPEG_BYTES, "image/jpeg")
    assert second.status_code == 200, second.text
    new_path = Path(second.json()["profile_picture_path"])

    assert new_path.exists()
    assert not old_path.exists(), "the replaced picture should be deleted"

    webp = _upload_picture(client, headers, WEBP_BYTES, "image/webp")
    assert webp.status_code == 200, webp.text


# ----------------------------------------------------------------------
# /health: Redis connection is closed
# ----------------------------------------------------------------------


def test_health_closes_redis_connection(monkeypatch):
    import redis

    import app.api.health as health

    closed = []
    real_close = redis.Redis.close

    def spy_close(self, *args, **kwargs):
        closed.append(True)
        return real_close(self, *args, **kwargs)

    monkeypatch.setattr(redis.Redis, "close", spy_close)

    result = health.check_redis()  # nothing listens on 6399 -> down

    assert result["status"] == "down"
    # check_redis() closes its client explicitly. redis-py may also call
    # close() during its own teardown, so only require at least one call.
    assert closed, "check_redis() must close its Redis client"


# ----------------------------------------------------------------------
# SSE ordering when saving the history fails
# ----------------------------------------------------------------------


def test_save_failure_sends_error_before_sources_then_done(client, monkeypatch):
    import app.api.chat as chat
    from tests.conftest import register_and_login as _login  # noqa: F401

    headers = register_and_login(client, "sse-save@example.com")
    document_id = upload(client, headers).json()["document_id"]
    process(document_id)
    session_id = client.post(
        "/sessions", headers=headers, json={"document_id": document_id}
    ).json()["session_id"]

    def fake_stream(question, context):
        yield "Answer."

    def broken_save(*args, **kwargs):
        raise RuntimeError("mysql went away")

    monkeypatch.setattr(chat, "generate_answer_stream", fake_stream)
    monkeypatch.setattr(chat, "save_exchange", broken_save)

    from tests.test_task3 import parse_sse

    response = client.post(
        "/chat/stream",
        headers=headers,
        json={"session_id": session_id, "question": "Hi?"},
    )
    events = parse_sse(response.text)

    assert events[-1] == "[DONE]"
    assert events[-2].startswith("[SOURCES] ")
    assert events[-3] == f"[ERROR] {chat.SAVE_ERROR_MESSAGE}"


# ----------------------------------------------------------------------
# Upload: no orphaned file when the database write fails
# ----------------------------------------------------------------------


def test_upload_removes_file_when_database_write_fails(client, monkeypatch):
    from sqlalchemy.orm import Session

    from app.core.config import settings

    headers = register_and_login(client, "orphan@example.com")
    upload_dir = settings.upload_dir
    before = set(upload_dir.glob("*")) if upload_dir.exists() else set()

    real_commit = Session.commit
    state = {"fail_next": True}

    def flaky_commit(self):
        if state["fail_next"]:
            state["fail_next"] = False
            raise RuntimeError("simulated database failure")
        return real_commit(self)

    monkeypatch.setattr(Session, "commit", flaky_commit)

    with pytest.raises(RuntimeError):
        upload(client, headers, name="orphan.txt", content=b"orphan content")

    after = set(upload_dir.glob("*")) if upload_dir.exists() else set()
    assert not [p for p in after - before if "orphan.txt" in p.name]
