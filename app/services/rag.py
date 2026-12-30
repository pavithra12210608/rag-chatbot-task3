"""
History-aware, document-specific retrieval shared by /chat and /chat/stream.

This is the Task 2 /chat logic moved out of the route so that the normal
and the streaming endpoints use exactly the same steps:

1. validate the question and the session owner
2. check the session's document is "completed"
3. load recent history and build the retrieval query
4. retrieve chunks of that document only
5. build the LLM context and prompt
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import ChatMessage, ChatSession, Document, DocumentStatus
from app.services.embeddings import generate_embeddings
from app.services.vector_store import query_chunks


logger = logging.getLogger("rag-chatbot.rag")


NO_CONTEXT_ANSWER = (
    "I could not find relevant information in this document "
    "to answer your question."
)


@dataclass
class PreparedChat:
    session_id: int
    document_id: int
    question: str
    prompt_question: str = ""
    context: str = ""
    retrieved_chunks: list[dict] = field(default_factory=list)

    @property
    def has_context(self) -> bool:
        return bool(self.retrieved_chunks)

    @property
    def sources(self) -> list[dict]:
        return build_sources(self.retrieved_chunks)


# ----------------------------------------------------------------------
# Ownership helpers
# ----------------------------------------------------------------------


def get_owned_session(db: Session, user_id: int, session_id: int) -> ChatSession:
    session = (
        db.query(ChatSession)
        .filter(
            ChatSession.id == session_id,
            ChatSession.user_id == user_id,
        )
        .first()
    )

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found or access denied.",
        )

    return session


def get_owned_document(db: Session, user_id: int, document_id: int) -> Document:
    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.user_id == user_id,
        )
        .first()
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found or access denied.",
        )

    return document


def ensure_document_completed(document: Document) -> None:
    if document.status != DocumentStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Document is not ready for chatting "
                f"(current status: '{document.status}'). "
                "Wait until its status is 'completed'."
            ),
        )


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


def retrieve_relevant_chunks(
    question: str,
    user_id: int,
    document_id: int,
    top_k: int | None = None,
) -> list[dict]:
    """Embed the question and search only the chunks of one document."""
    if not question.strip():
        return []

    question_embedding = generate_embeddings([question])[0]

    return query_chunks(
        question_embedding=question_embedding,
        user_id=user_id,
        document_id=document_id,
        top_k=top_k or settings.top_k,
    )


def build_sources(chunks: list[dict]) -> list[dict]:
    return [
        {
            "document_name": chunk["filename"],
            "page": chunk.get("page"),
            "filename": chunk["filename"],
            "chunk_index": chunk["chunk_index"],
            "distance": chunk["distance"],
        }
        for chunk in chunks
    ]


def prepare_chat(
    db: Session,
    user_id: int,
    session_id: int,
    question: str,
) -> PreparedChat:
    """Run every step before the LLM call. Raises HTTPException on errors."""

    # 1. Validate question
    question = question.strip()

    if not question:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question cannot be empty.",
        )

    # 2. Validate session ownership
    session = get_owned_session(db, user_id, session_id)

    # 3. Session document must belong to the user and be completed
    document = get_owned_document(db, user_id, session.document_id)
    ensure_document_completed(document)

    # 4. Load conversation history
    history = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.id.asc())
        .all()
    )

    recent_history = history[-settings.history_messages:]

    history_text = "\n".join(
        f"{message.role}: {message.content}"
        for message in recent_history
    )

    # 5. Build retrieval query
    if history_text:
        retrieval_query = (
            f"Previous conversation:\n{history_text}\n\n"
            f"Current question:\n{question}"
        )
    else:
        retrieval_query = question

    # 6. Retrieve from the vector store
    try:
        retrieved_chunks = retrieve_relevant_chunks(
            question=retrieval_query,
            user_id=user_id,
            document_id=document.id,
        )
    except Exception as error:
        logger.exception("Document retrieval failed.")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve document information.",
        ) from error

    prepared = PreparedChat(
        session_id=session.id,
        document_id=document.id,
        question=question,
        retrieved_chunks=retrieved_chunks,
    )

    if not retrieved_chunks:
        return prepared

    # 7. Build LLM context and prompt
    prepared.context = "\n\n---\n\n".join(
        (
            f"Source: {chunk['filename']}\n"
            + (f"Page: {chunk['page']}\n" if chunk.get("page") else "")
            + f"Chunk: {chunk['chunk_index']}\n"
            f"Content:\n{chunk['text']}"
        )
        for chunk in retrieved_chunks
    )

    conversation_context = (
        f"Previous conversation:\n{history_text}\n\n"
        if history_text
        else ""
    )

    prepared.prompt_question = (
        f"{conversation_context}"
        f"Current question: {question}\n\n"
        "Answer the current question using the supplied document "
        "context. Use conversation history only to resolve references "
        "in follow-up questions. If the document does not contain the "
        "answer, say so rather than inventing information."
    )

    return prepared


# ----------------------------------------------------------------------
# History
# ----------------------------------------------------------------------


def save_exchange(
    db: Session,
    session_id: int,
    question: str,
    answer: str,
) -> None:
    """Save the user question and the assistant answer to MySQL."""
    try:
        db.add_all(
            [
                ChatMessage(
                    session_id=session_id,
                    role="user",
                    content=question,
                ),
                ChatMessage(
                    session_id=session_id,
                    role="assistant",
                    content=answer,
                ),
            ]
        )

        session = db.get(ChatSession, session_id)

        if session is not None:
            session.updated_at = datetime.now(timezone.utc).replace(
                tzinfo=None
            )

        db.commit()

    except Exception:
        db.rollback()
        raise
