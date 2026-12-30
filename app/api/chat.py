"""
Chat endpoints.

POST /chat         - complete answer as JSON (unchanged from Task 2)
POST /chat/stream  - answer streamed as Server-Sent Events:

    data: Employees can carry
    data: forward up to 5 unused
    ...
    data: [SOURCES] [{"document_name": "employee_policy.pdf", "page": 2, ...}]
    data: [DONE]

If the LLM fails mid-stream an "[ERROR] ..." event is sent before [DONE].
"""

import json
import logging
import re
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import SessionLocal, get_db
from app.models import User
from app.schemas.chat import ChatRequest
from app.services.llm import (
    NO_ANSWER_TEXT,
    generate_answer,
    generate_answer_stream,
)
from app.services.rag import NO_CONTEXT_ANSWER, prepare_chat, save_exchange


router = APIRouter(tags=["Chat"])

logger = logging.getLogger("rag-chatbot.chat")

LLM_ERROR_MESSAGE = "Failed to generate an answer. Please try again."
SAVE_ERROR_MESSAGE = (
    "The answer was generated but could not be saved to history."
)

# A word plus the whitespace after it (or leading whitespace on its own).
_WORD_PATTERN = re.compile(r"\s*\S+\s*|\s+")


# ----------------------------------------------------------------------
# POST /chat  (non-streaming, Task 2 behaviour)
# ----------------------------------------------------------------------


@router.post("/chat")
def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prepared = prepare_chat(
        db, current_user.id, request.session_id, request.question
    )

    if not prepared.has_context:
        answer = NO_CONTEXT_ANSWER
    else:
        try:
            answer = generate_answer(
                question=prepared.prompt_question,
                context=prepared.context,
            )
        except Exception as error:
            logger.exception("Gemini answer generation failed.")

            raise HTTPException(
                status_code=502,
                detail="Failed to generate an answer.",
            ) from error

    try:
        save_exchange(db, prepared.session_id, prepared.question, answer)
    except Exception as error:
        logger.exception("Saving chat history failed.")

        raise HTTPException(
            status_code=500,
            detail=SAVE_ERROR_MESSAGE,
        ) from error

    return {
        "session_id": prepared.session_id,
        "document_id": prepared.document_id,
        "question": prepared.question,
        "answer": answer,
        "sources": prepared.sources,
    }


# ----------------------------------------------------------------------
# POST /chat/stream  (Server-Sent Events)
# ----------------------------------------------------------------------


def sse_event(data: str) -> str:
    """Format one SSE message. Multi-line data uses several data: lines."""
    return "".join(f"data: {line}\n" for line in data.split("\n")) + "\n"


def split_into_words(text: str) -> list[str]:
    return _WORD_PATTERN.findall(text)


@router.post("/chat/stream")
def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Same history-aware, document-filtered retrieval as /chat.
    # Validation errors (404 / 409 / 400) are returned as normal JSON.
    prepared = prepare_chat(
        db, current_user.id, request.session_id, request.question
    )

    if prepared.has_context:
        pieces = generate_answer_stream(
            question=prepared.prompt_question,
            context=prepared.context,
        )

        # Start the LLM call now so that an immediate failure
        # (bad API key, quota, network) returns a clear 502.
        try:
            first_piece = next(pieces, None)
        except Exception as error:
            logger.exception("Gemini streaming failed to start.")

            raise HTTPException(
                status_code=502,
                detail=LLM_ERROR_MESSAGE,
            ) from error
    else:
        pieces = iter(())
        first_piece = NO_CONTEXT_ANSWER

    def event_stream() -> Iterator[str]:
        answer_parts: list[str] = []

        # 1. Stream the answer in small parts
        try:
            if first_piece:
                for word in split_into_words(first_piece):
                    answer_parts.append(word)
                    yield sse_event(word)

            for piece in pieces:
                for word in split_into_words(piece):
                    answer_parts.append(word)
                    yield sse_event(word)

        except Exception:
            logger.exception("Gemini streaming failed mid-answer.")
            yield sse_event(f"[ERROR] {LLM_ERROR_MESSAGE}")
            yield sse_event("[DONE]")
            return

        answer = "".join(answer_parts).strip()

        if not answer:
            answer = NO_ANSWER_TEXT
            yield sse_event(answer)

        # 2. Save the complete question + answer
        save_failed = False
        history_db = SessionLocal()

        try:
            save_exchange(
                history_db,
                prepared.session_id,
                prepared.question,
                answer,
            )
        except Exception:
            logger.exception("Saving streamed chat history failed.")
            save_failed = True
        finally:
            history_db.close()

        # 3. Any error notice first, then sources immediately before [DONE]
        if save_failed:
            yield sse_event(f"[ERROR] {SAVE_ERROR_MESSAGE}")

        yield sse_event(
            "[SOURCES] " + json.dumps(prepared.sources, ensure_ascii=False)
        )

        yield sse_event("[DONE]")

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
