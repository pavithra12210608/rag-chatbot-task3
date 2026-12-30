from datetime import datetime

from pydantic import BaseModel


class UploadResponse(BaseModel):
    document_id: int
    filename: str
    status: str
    message: str


class DocumentStatusResponse(BaseModel):
    document_id: int
    status: str
    error_message: str | None = None
    processed_at: datetime | None = None


class DocumentItem(BaseModel):
    id: int
    filename: str
    status: str
    error_message: str | None = None
    uploaded_at: datetime | None = None
    processed_at: datetime | None = None


class DocumentListResponse(BaseModel):
    documents: list[DocumentItem]
