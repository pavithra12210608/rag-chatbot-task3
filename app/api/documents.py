"""
Document upload, listing and processing status.

Upload now only saves the file, creates a "pending" MySQL record and sends a
Celery task. Extraction, chunking and embedding run in the Celery worker.
"""

import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models import Document, DocumentStatus, User
from app.schemas.documents import (
    DocumentItem,
    DocumentListResponse,
    DocumentStatusResponse,
    UploadResponse,
)
from app.services.document_processor import validate_file
from app.services.rag import get_owned_document
from app.workers.tasks import process_document


router = APIRouter(tags=["Documents"])

logger = logging.getLogger("rag-chatbot.documents")

READ_BLOCK_SIZE = 1024 * 1024


def _read_upload(file: UploadFile) -> bytes:
    """Read the upload in blocks and stop as soon as the size limit is hit."""
    limit = settings.max_upload_size_bytes
    content = bytearray()

    while True:
        block = file.file.read(READ_BLOCK_SIZE)

        if not block:
            break

        content.extend(block)

        if len(content) > limit:
            raise HTTPException(
                status_code=413,
                detail=(
                    "File is too large. Maximum allowed size is "
                    f"{settings.max_upload_size_mb} MB."
                ),
            )

    return bytes(content)


def _remove_orphan_file(db: Session, file_path: Path) -> None:
    """Delete a stored upload that no document row refers to any more."""
    db.rollback()

    still_referenced = (
        db.query(Document.id)
        .filter(Document.file_path == file_path.as_posix())
        .first()
        is not None
    )

    if not still_referenced and file_path.exists():
        file_path.unlink(missing_ok=True)
        logger.info("Removed orphaned upload '%s'.", file_path.name)


def _queue_processing(document_id: int) -> None:
    process_document.apply_async(
        args=[document_id],
        retry=True,
        retry_policy={
            "max_retries": 2,
            "interval_start": 0,
            "interval_step": 0.5,
            "interval_max": 1,
        },
    )


@router.post(
    "/upload",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=UploadResponse,
)
def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        # 1. Validate filename and type
        filename = Path(file.filename or "").name

        if not filename or filename in {".", ".."}:
            raise HTTPException(
                status_code=400,
                detail="A valid filename is required.",
            )

        try:
            validate_file(filename)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

        # 2. Read file (with size limit)
        content = _read_upload(file)

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty.",
            )

        # 3. Duplicate check (same user + same content + same name)
        file_hash = hashlib.sha256(content).hexdigest()
        stored_filename = f"user_{current_user.id}_{file_hash[:16]}_{filename}"
        file_path = settings.upload_dir / stored_filename

        duplicate = (
            db.query(Document)
            .filter(
                Document.user_id == current_user.id,
                Document.file_path == file_path.as_posix(),
                Document.status != DocumentStatus.FAILED,
            )
            .first()
        )

        if duplicate is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "You have already uploaded this document "
                    f"(document_id={duplicate.id}, "
                    f"status='{duplicate.status}')."
                ),
            )

        # 4. Save the file locally and 5. create the "pending" MySQL record.
        #    If the database write fails, remove the file we just wrote so it
        #    does not stay on disk as an orphan.
        try:
            settings.upload_dir.mkdir(parents=True, exist_ok=True)
            file_path.write_bytes(content)

            document = Document(
                user_id=current_user.id,
                filename=filename,
                file_path=file_path.as_posix(),
                status=DocumentStatus.PENDING,
            )
            db.add(document)
            db.commit()
            db.refresh(document)

        except Exception:
            logger.exception("Storing upload '%s' failed.", filename)
            _remove_orphan_file(db, file_path)
            raise

    finally:
        file.file.close()

    # 6. Send the Celery task and return immediately
    try:
        _queue_processing(document.id)

    except Exception as error:
        logger.exception(
            "Could not queue document_id=%s for processing.", document.id
        )

        document.status = DocumentStatus.FAILED
        document.error_message = (
            "Could not start background processing because the task "
            "queue (Redis) is not reachable. Please upload again later."
        )
        document.processed_at = datetime.now(timezone.utc).replace(
            tzinfo=None
        )
        db.commit()

        raise HTTPException(
            status_code=503,
            detail=document.error_message,
        ) from error

    logger.info(
        "Queued document_id=%s ('%s') for background processing.",
        document.id,
        document.filename,
    )

    return UploadResponse(
        document_id=document.id,
        filename=document.filename,
        status=document.status,
        message="Document uploaded. Processing has started.",
    )


@router.get("/documents", response_model=DocumentListResponse)
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    documents = (
        db.query(Document)
        .filter(Document.user_id == current_user.id)
        .order_by(Document.id.desc())
        .all()
    )

    return DocumentListResponse(
        documents=[
            DocumentItem(
                id=doc.id,
                filename=doc.filename,
                status=doc.status,
                error_message=doc.error_message,
                uploaded_at=doc.uploaded_at,
                processed_at=doc.processed_at,
            )
            for doc in documents
        ]
    )


@router.get(
    "/documents/{document_id}/status",
    response_model=DocumentStatusResponse,
)
def get_document_status(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # 404 for other users' documents: never reveal that they exist.
    document = get_owned_document(db, current_user.id, document_id)

    return DocumentStatusResponse(
        document_id=document.id,
        status=document.status,
        error_message=document.error_message,
        processed_at=document.processed_at,
    )
