from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import ChatMessage, ChatSession, User
from app.schemas.chat import SessionCreateRequest
from app.services.rag import (
    ensure_document_completed,
    get_owned_document,
    get_owned_session,
)


router = APIRouter(tags=["Chat Sessions"])


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    request: SessionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # 404 if the document is missing or not the user's,
    # 409 if it is still pending / processing or has failed.
    document = get_owned_document(db, current_user.id, request.document_id)
    ensure_document_completed(document)

    session = ChatSession(
        user_id=current_user.id,
        document_id=document.id,
        title=(
            request.title.strip()
            or f"Chat about {document.filename}"
        ),
    )

    db.add(session)
    db.commit()
    db.refresh(session)

    return {
        "session_id": session.id,
        "document_id": session.document_id,
        "title": session.title,
        "created_at": session.created_at,
    }


@router.get("/sessions")
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        .all()
    )

    return {
        "sessions": [
            {
                "session_id": session.id,
                "document_id": session.document_id,
                "title": session.title,
                "created_at": session.created_at,
                "updated_at": session.updated_at,
            }
            for session in sessions
        ]
    }


@router.get("/sessions/{session_id}/messages")
def get_session_messages(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = get_owned_session(db, current_user.id, session_id)

    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )

    return {
        "session_id": session.id,
        "document_id": session.document_id,
        "messages": [
            {
                "message_id": message.id,
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at,
            }
            for message in messages
        ],
    }
