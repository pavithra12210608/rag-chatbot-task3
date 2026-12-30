from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1)
    session_id: int = Field(..., gt=0)


class SessionCreateRequest(BaseModel):
    document_id: int = Field(..., gt=0)
    title: str = Field(
        default="New Chat",
        min_length=1,
        max_length=255,
    )
