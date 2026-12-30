"""
Background document processing.

pending -> processing -> completed
                      -> failed (error_message saved in MySQL)
"""

import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pypdf.errors import PdfReadError
from sqlalchemy import and_, or_, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Document, DocumentStatus
from app.services.document_processor import extract_chunks
from app.services.embeddings import generate_embeddings
from app.services.vector_store import delete_document_chunks, store_chunks
from app.workers.celery_app import celery_app


logger = logging.getLogger("rag-chatbot.worker")


class DocumentProcessingError(Exception):
    """An error whose message is safe and readable for the end user."""


def _utc_now() -> datetime:
    # MySQL DATETIME has no time zone: store naive UTC. Whole seconds only:
    # MySQL DATETIME drops fractions, so a claim token must survive a round
    # trip unchanged or the ownership check would never match.
    return (
        datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    )


def _claim_document(db: Session, document_id: int) -> datetime | None:
    """Atomically move a document to PROCESSING.

    Returns the claim token (the claim timestamp) when this worker won the
    claim, or None when another worker owns the document or it is completed.
    A claim older than ``processing_stale_seconds`` belongs to a worker that
    died, so it may be taken over.
    """
    now = _utc_now()
    stale_before = now - timedelta(seconds=settings.processing_stale_seconds)

    claimable = or_(
        Document.status.in_([DocumentStatus.PENDING, DocumentStatus.FAILED]),
        and_(
            Document.status == DocumentStatus.PROCESSING,
            or_(
                Document.processing_started_at.is_(None),
                Document.processing_started_at < stale_before,
            ),
        ),
    )

    result = db.execute(
        update(Document)
        .where(Document.id == document_id, claimable)
        .values(
            status=DocumentStatus.PROCESSING,
            error_message=None,
            processed_at=None,
            processing_started_at=now,
        )
        .execution_options(synchronize_session=False)
    )
    db.commit()

    return now if result.rowcount == 1 else None


def _owns_claim(db: Session, document_id: int, claim_token: datetime) -> bool:
    """True while this worker still holds the claim on the document."""
    return (
        db.query(Document.id)
        .filter(
            Document.id == document_id,
            Document.status == DocumentStatus.PROCESSING,
            Document.processing_started_at == claim_token,
        )
        .first()
        is not None
    )


def _finish_document(
    db: Session,
    document_id: int,
    claim_token: datetime,
    **values,
) -> bool:
    """Write the final status only if this worker still owns the claim."""
    result = db.execute(
        update(Document)
        .where(
            Document.id == document_id,
            Document.status == DocumentStatus.PROCESSING,
            Document.processing_started_at == claim_token,
        )
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    db.commit()

    return result.rowcount == 1


def _readable_error(error: Exception) -> str:
    if isinstance(error, DocumentProcessingError):
        return str(error)

    if isinstance(error, PdfReadError):
        return "The PDF file is corrupted or cannot be read."

    if isinstance(error, FileNotFoundError):
        return "The uploaded file could not be found on the server."

    message = str(error).strip() or error.__class__.__name__

    return f"Processing failed: {message}"[:1000]


def run_document_pipeline(document: Document) -> int:
    """Extract -> chunk -> embed -> store. Returns the number of chunks."""
    file_path = Path(document.file_path)

    if not file_path.exists():
        raise FileNotFoundError(str(file_path))

    # 1 + 2. Extract text and split it into chunks (Task 2 logic)
    chunks = extract_chunks(
        file_path,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )

    if not chunks:
        raise DocumentProcessingError(
            "Could not extract any text from the document."
        )

    logger.info(
        "document_id=%s split into %s chunks.",
        document.id,
        len(chunks),
    )

    # 3. Generate embeddings
    embeddings = generate_embeddings([chunk["text"] for chunk in chunks])

    if len(embeddings) != len(chunks):
        raise DocumentProcessingError(
            "Number of embeddings does not match number of chunks."
        )

    # 4. Store in the vector database (remove leftovers of earlier attempts)
    delete_document_chunks(document.id)

    stored_count = store_chunks(
        document_id=document.id,
        user_id=document.user_id,
        filename=document.filename,
        chunks=chunks,
        embeddings=embeddings,
    )

    if stored_count != len(chunks):
        delete_document_chunks(document.id)

        raise DocumentProcessingError(
            "Not all document chunks were stored in the vector database."
        )

    return stored_count


@celery_app.task(name="documents.process_document")
def process_document(document_id: int) -> dict:
    """Process one document. Safe to deliver more than once.

    Only one worker can hold the claim at a time (atomic conditional UPDATE).
    Every final status write and every destructive vector delete is guarded by
    the claim, so a duplicate or late delivery cannot corrupt the document.
    """
    started = time.perf_counter()

    db = SessionLocal()

    try:
        document = db.get(Document, document_id)

        if document is None:
            logger.error(
                "Document processing skipped: document_id=%s not found.",
                document_id,
            )
            return {"document_id": document_id, "status": "missing"}

        if document.status == DocumentStatus.COMPLETED:
            logger.info(
                "document_id=%s already completed; nothing to do.",
                document_id,
            )
            return {"document_id": document_id, "status": document.status}

        claim_token = _claim_document(db, document_id)

        if claim_token is None:
            logger.warning(
                "document_id=%s is owned by another worker or not claimable; "
                "skipping this delivery.",
                document_id,
            )
            return {"document_id": document_id, "status": "skipped"}

        document = db.get(Document, document_id)

        logger.info(
            "Document processing STARTED: document_id=%s filename='%s'",
            document.id,
            document.filename,
        )

        try:
            chunk_count = run_document_pipeline(document)

        except Exception as error:
            elapsed = time.perf_counter() - started
            db.rollback()

            message = _readable_error(error)

            # Only the current owner may remove vectors or mark the failure.
            if _owns_claim(db, document_id, claim_token):
                try:
                    delete_document_chunks(document_id)
                except Exception:
                    logger.exception(
                        "Vector cleanup failed for document_id=%s",
                        document_id,
                    )

                _finish_document(
                    db,
                    document_id,
                    claim_token,
                    status=DocumentStatus.FAILED,
                    error_message=message,
                    processed_at=_utc_now(),
                )
            else:
                logger.warning(
                    "Lost the claim on document_id=%s; not marking it failed.",
                    document_id,
                )

            logger.error(
                "Document processing FAILED: document_id=%s "
                "time_taken=%.2fs error=%s",
                document_id,
                elapsed,
                message,
                exc_info=error,
            )

            return {"document_id": document_id, "status": "failed"}

        completed = _finish_document(
            db,
            document_id,
            claim_token,
            status=DocumentStatus.COMPLETED,
            error_message=None,
            processed_at=_utc_now(),
        )

        elapsed = time.perf_counter() - started

        if not completed:
            # Another worker took over after a stale claim. Its vector write
            # uses the same ids (doc_<id>_<i>), so the final vectors converge.
            logger.warning(
                "Claim on document_id=%s was taken over before completion; "
                "leaving status to the current owner.",
                document_id,
            )
            return {"document_id": document_id, "status": "superseded"}

        logger.info(
            "Document processing COMPLETED: document_id=%s chunks=%s "
            "time_taken=%.2fs",
            document_id,
            chunk_count,
            elapsed,
        )

        return {
            "document_id": document_id,
            "status": DocumentStatus.COMPLETED,
            "chunks": chunk_count,
            "time_taken_seconds": round(elapsed, 2),
        }

    finally:
        db.close()
