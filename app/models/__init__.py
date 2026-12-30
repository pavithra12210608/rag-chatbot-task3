"""
SQLAlchemy models.

Importing this package registers every table on ``Base.metadata``, which is
what Alembic autogenerate compares against the database.
"""

from app.core.database import Base
from app.models.chat import ChatMessage, ChatSession
from app.models.document import Document, DocumentStatus
from app.models.user import User

__all__ = [
    "Base",
    "User",
    "Document",
    "DocumentStatus",
    "ChatSession",
    "ChatMessage",
]
