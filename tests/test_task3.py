import json
import subprocess
import sys
import textwrap

import pytest

from tests.conftest import ROOT, fake_embeddings, register_and_login


POLICY_TEXT = (
    "Employee Leave Policy. Employees can carry forward up to 5 unused "
    "annual leave days to the next year. Sick leave cannot be carried "
    "forward. Remote work is allowed two days per week with manager "
    "approval. "
) * 20


def upload(client, headers, name="employee_policy.txt", content=None):
    content = POLICY_TEXT.encode() if content is None else content
    return client.post(
        "/upload",
        headers=headers,
        files={"file": (name, content, "text/plain")},
    )


def process(document_id):
    from app.workers.tasks import process_document

    # Run the Celery task body directly (what the worker does).
    return process_document.run(document_id)


def parse_sse(body: str) -> list[str]:
    events = []
    for block in body.split("\n\n"):
        lines = [line[6:] for line in block.split("\n") if line.startswith("data: ")]
        if lines:
            events.append("\n".join(lines))
    return events


# ----------------------------------------------------------------------
# User story 1 - background processing
# ----------------------------------------------------------------------


def test_upload_returns_202_pending_and_queues_task(client):
    headers = register_and_login(client, "a@example.com")

    response = upload(client, headers)

    assert response.status_code == 202, response.text
    body = response.json()
    assert body["status"] == "pending"
    assert body["filename"] == "employee_policy.txt"
    assert body["message"] == "Document uploaded. Processing has started."
    assert client.queued == [body["document_id"]]

    status = client.get(
        f"/documents/{body['document_id']}/status", headers=headers
    ).json()
    assert status == {
        "document_id": body["document_id"],
        "status": "pending",
        "error_message": None,
        "processed_at": None,
    }


def test_worker_marks_document_completed(client):
    headers = register_and_login(client, "a@example.com")
    document_id = upload(client, headers).json()["document_id"]

    result = process(document_id)

    assert result["status"] == "completed"
    assert result["chunks"] > 1

    status = client.get(
        f"/documents/{document_id}/status", headers=headers
    ).json()
    assert status["status"] == "completed"
    assert status["error_message"] is None
    assert status["processed_at"] is not None

    listed = client.get("/documents", headers=headers).json()["documents"]
    assert listed[0]["id"] == document_id
    assert listed[0]["status"] == "completed"


def test_worker_marks_broken_pdf_failed_with_message(client):
    headers = register_and_login(client, "a@example.com")
    document_id = upload(
        client, headers, name="broken.pdf", content=b"this is not a pdf"
    ).json()["document_id"]

    result = process(document_id)

    assert result["status"] == "failed"
    status = client.get(
        f"/documents/{document_id}/status", headers=headers
    ).json()
    assert status["status"] == "failed"
    assert status["error_message"]
    assert status["processed_at"] is not None


def test_empty_text_document_fails_readably(client):
    headers = register_and_login(client, "a@example.com")
    document_id = upload(
        client, headers, name="blank.txt", content=b"   \n\n  "
    ).json()["document_id"]

    process(document_id)

    status = client.get(
        f"/documents/{document_id}/status", headers=headers
    ).json()
    assert status["status"] == "failed"
    assert status["error_message"] == (
        "Could not extract any text from the document."
    )


def test_status_only_for_own_documents(client):
    owner = register_and_login(client, "owner@example.com")
    other = register_and_login(client, "other@example.com")
    document_id = upload(client, owner).json()["document_id"]

    response = client.get(f"/documents/{document_id}/status", headers=other)

    assert response.status_code == 404


def test_upload_validation(client):
    headers = register_and_login(client, "a@example.com")

    assert upload(client, headers, name="x.docx").status_code == 400
    assert upload(client, headers, content=b"").status_code == 400
    too_big = b"a" * (1024 * 1024 + 1)
    assert upload(client, headers, content=too_big).status_code == 413

    assert upload(client, headers).status_code == 202
    duplicate = upload(client, headers)
    assert duplicate.status_code == 409


def test_queue_failure_marks_document_failed(client, monkeypatch):
    import app.api.documents as documents

    def broken_queue(document_id):
        raise ConnectionError("redis down")

    monkeypatch.setattr(documents, "_queue_processing", broken_queue)
    headers = register_and_login(client, "a@example.com")

    response = upload(client, headers)
    assert response.status_code == 503

    listed = client.get("/documents", headers=headers).json()["documents"]
    assert listed[0]["status"] == "failed"
    assert "Redis" in listed[0]["error_message"]


def test_session_only_for_completed_documents(client):
    headers = register_and_login(client, "a@example.com")
    document_id = upload(client, headers).json()["document_id"]

    response = client.post(
        "/sessions", headers=headers, json={"document_id": document_id}
    )
    assert response.status_code == 409
    assert "pending" in response.json()["detail"]

    process(document_id)

    response = client.post(
        "/sessions", headers=headers, json={"document_id": document_id}
    )
    assert response.status_code == 201

    other = register_and_login(client, "b@example.com")
    response = client.post(
        "/sessions", headers=other, json={"document_id": document_id}
    )
    assert response.status_code == 404


# ----------------------------------------------------------------------
# /health
# ----------------------------------------------------------------------


def test_health_reports_redis(client, monkeypatch):
    import app.api.health as health

    auth = ("health", "health-pass")
    real_check_redis = health.check_redis

    assert client.get("/health", auth=("health", "wrong")).status_code == 401

    monkeypatch.setattr(health, "check_redis", lambda: {"status": "up"})
    response = client.get("/health", auth=auth)
    assert response.status_code == 200
    assert response.json()["redis"]["status"] == "up"
    assert response.json()["database"]["status"] == "up"

    # Real check against a port where nothing runs -> down
    monkeypatch.setattr(health, "check_redis", real_check_redis)
    response = client.get("/health", auth=auth)
    assert response.status_code == 503
    assert response.json()["redis"]["status"] == "down"


# ----------------------------------------------------------------------
# User story 2 - streaming chat
# ----------------------------------------------------------------------


@pytest.fixture()
def chat_session(client):
    headers = register_and_login(client, "chat@example.com")
    document_id = upload(client, headers).json()["document_id"]
    process(document_id)
    session_id = client.post(
        "/sessions", headers=headers, json={"document_id": document_id}
    ).json()["session_id"]
    return headers, session_id


def test_chat_stream_sends_parts_sources_and_saves(client, chat_session, monkeypatch):
    import app.api.chat as chat

    seen = {}

    def fake_stream(question, context):
        seen["question"] = question
        seen["context"] = context
        yield "Employees can carry "
        yield "forward up to 5 unused "
        yield "annual leave days."

    monkeypatch.setattr(chat, "generate_answer_stream", fake_stream)
    headers, session_id = chat_session

    response = client.post(
        "/chat/stream",
        headers=headers,
        json={"session_id": session_id, "question": "How many leave days carry over?"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")

    events = parse_sse(response.text)
    assert events[-1] == "[DONE]"
    assert events[-2].startswith("[SOURCES] ")
    answer_parts = events[:-2]
    assert len(answer_parts) > 3
    assert "".join(answer_parts) == (
        "Employees can carry forward up to 5 unused annual leave days."
    )

    sources = json.loads(events[-2][len("[SOURCES] "):])
    assert sources and sources[0]["document_name"] == "employee_policy.txt"
    assert "carry forward" in seen["context"]

    history = client.get(
        f"/sessions/{session_id}/messages", headers=headers
    ).json()["messages"]
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1]["content"] == (
        "Employees can carry forward up to 5 unused annual leave days."
    )

    # Follow-up question uses session history, like /chat
    def second_stream(question, context):
        seen["question2"] = question
        yield "Yes."

    monkeypatch.setattr(chat, "generate_answer_stream", second_stream)
    client.post(
        "/chat/stream",
        headers=headers,
        json={"session_id": session_id, "question": "And sick leave?"},
    )
    assert "Previous conversation" in seen["question2"]
    assert "annual leave days" in seen["question2"]


def test_chat_stream_llm_failure_at_start_returns_502(client, chat_session, monkeypatch):
    import app.api.chat as chat

    def failing_stream(question, context):
        raise RuntimeError("API key invalid")
        yield  # pragma: no cover

    monkeypatch.setattr(chat, "generate_answer_stream", failing_stream)
    headers, session_id = chat_session

    response = client.post(
        "/chat/stream",
        headers=headers,
        json={"session_id": session_id, "question": "Hi?"},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == chat.LLM_ERROR_MESSAGE


def test_chat_stream_llm_failure_mid_stream_sends_error(client, chat_session, monkeypatch):
    import app.api.chat as chat

    def half_stream(question, context):
        yield "Employees can "
        raise RuntimeError("connection reset")

    monkeypatch.setattr(chat, "generate_answer_stream", half_stream)
    headers, session_id = chat_session

    response = client.post(
        "/chat/stream",
        headers=headers,
        json={"session_id": session_id, "question": "Hi?"},
    )

    events = parse_sse(response.text)
    assert events[-1] == "[DONE]"
    assert events[-2].startswith("[ERROR] ")

    history = client.get(
        f"/sessions/{session_id}/messages", headers=headers
    ).json()["messages"]
    assert history == []


def test_chat_stream_rejects_other_users_session(client, chat_session):
    _, session_id = chat_session
    other = register_and_login(client, "intruder@example.com")

    response = client.post(
        "/chat/stream",
        headers=other,
        json={"session_id": session_id, "question": "Hi?"},
    )
    assert response.status_code == 404


def test_non_streaming_chat_still_works(client, chat_session, monkeypatch):
    import app.api.chat as chat

    monkeypatch.setattr(
        chat, "generate_answer", lambda question, context: "Five days."
    )
    headers, session_id = chat_session

    response = client.post(
        "/chat",
        headers=headers,
        json={"session_id": session_id, "question": "How many days?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Five days."
    assert body["sources"][0]["filename"] == "employee_policy.txt"


def test_sse_event_handles_newlines():
    from app.api.chat import sse_event, split_into_words

    assert sse_event("a\nb") == "data: a\ndata: b\n\n"
    words = split_into_words("Hello  world.\n\nNext line")
    assert "".join(words) == "Hello  world.\n\nNext line"
    assert len(words) == 4


# ----------------------------------------------------------------------
# Reused chunking logic + cross-process vector store
# ----------------------------------------------------------------------


def test_extract_chunks_matches_task2_chunking(tmp_path):
    from app.services.document_processor import (
        extract_chunks,
        extract_text,
        split_text_into_chunks,
    )

    path = tmp_path / "doc.txt"
    path.write_text("  " + POLICY_TEXT + "  ", encoding="utf-8")

    chunks = extract_chunks(path, 1000, 200)

    assert [c["text"] for c in chunks] == split_text_into_chunks(
        extract_text(path), 1000, 200
    )
    assert all(c["page"] is None for c in chunks)


def test_page_numbers_follow_pdf_pages(tmp_path, monkeypatch):
    import app.services.document_processor as processor

    pages = ["A" * 1500, "B" * 1500, "C" * 1500]
    monkeypatch.setattr(processor, "extract_pages_from_pdf", lambda path: pages)

    path = tmp_path / "doc.pdf"
    path.write_bytes(b"%PDF")
    chunks = processor.extract_chunks(path, 1000, 200)

    for chunk in chunks:
        first_letter = chunk["text"][0]
        assert chunk["page"] == "ABC".index(first_letter) + 1


def test_chroma_reader_sees_chunks_written_by_another_process(db_tables):
    """The API must see chunks that the Celery worker process stored."""
    from app.services import chroma_store

    # Reader opens the database first (like a running API).
    assert chroma_store.query_chunks([0.0] * 16, 99, 4242, 3) == []

    writer = textwrap.dedent(
        """
        from app.services import chroma_store
        chunks = [{"text": "remote work twice a week", "page": 2}]
        vector = [[1.0] + [0.0] * 15]
        chroma_store.store_chunks(4242, 99, "policy.pdf", chunks, vector)
        """
    )
    subprocess.run(
        [sys.executable, "-c", writer], cwd=ROOT, check=True, timeout=300
    )

    results = chroma_store.query_chunks(
        fake_embeddings(["remote"])[0], 99, 4242, 3
    )
    assert len(results) == 1
    assert results[0]["page"] == 2
    assert results[0]["filename"] == "policy.pdf"

    # Other users never see it
    assert chroma_store.query_chunks([1.0] + [0.0] * 15, 100, 4242, 3) == []
