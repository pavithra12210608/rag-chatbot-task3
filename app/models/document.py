from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class DocumentStatus:
    """Processing life-cycle: pending -> processing -> completed / failed."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    status = Column(String(50), server_default=DocumentStatus.PENDING)
    uploaded_at = Column(DateTime, server_default=func.now())

    # Added in Task 3 (migration 0002)
    error_message = Column(Text, nullable=True)
    processed_at = Column(DateTime, nullable=True)

    # Added in migration 0003: when the current worker claimed the document.
    processing_started_at = Column(DateTime, nullable=True)

    owner = relationship("User", back_populates="documents")
    chat_sessions = relationship("ChatSession", back_populates="document")
