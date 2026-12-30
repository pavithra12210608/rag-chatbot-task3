"""
ChromaDB vector store (reused from Task 2, extended with query/delete).

The Celery worker writes chunks and the API reads them, i.e. two processes
share one on-disk Chroma database. A Chroma client caches its index in
memory, so the reader opens a fresh client for every search to always see
the chunks the worker has just written.
"""

import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings


def _new_client():
    import chromadb

    try:
        from chromadb.api.shared_system_client import SharedSystemClient
    except ImportError:  # older chromadb releases
        from chromadb.api.client import SharedSystemClient

    # Drop cached clients so data written by the other process is loaded.
    SharedSystemClient.clear_system_cache()

    settings.chroma_persist_directory.mkdir(parents=True, exist_ok=True)

    return chromadb.PersistentClient(
        path=str(settings.chroma_persist_directory)
    )


# Serialises Chroma access inside one process (API thread pool).
_lock = threading.Lock()


@contextmanager
def _collection():
    with _lock:
        yield _new_client().get_or_create_collection(
            name=settings.chroma_collection_name
        )


def store_chunks(
    document_id: int,
    user_id: int,
    filename: str,
    chunks: list[dict],
    embeddings: list[list[float]],
) -> int:
    """Store chunks with user and document ownership metadata."""
    if not chunks:
        return 0

    if len(chunks) != len(embeddings):
        raise RuntimeError("Number of chunks and embeddings do not match.")

    uploaded_at = datetime.now(timezone.utc).isoformat()
    file_type = Path(filename).suffix.lower()

    ids = [f"doc_{document_id}_{index}" for index in range(len(chunks))]

    metadatas = []

    for index, chunk in enumerate(chunks):
        metadata = {
            "filename": filename,
            "file_type": file_type,
            "chunk_index": index,
            "uploaded_at": uploaded_at,
            "user_id": user_id,
            "document_id": document_id,
        }

        # Chroma metadata values cannot be None.
        if chunk.get("page") is not None:
            metadata["page"] = int(chunk["page"])

        metadatas.append(metadata)

    with _collection() as collection:
        collection.upsert(
            ids=ids,
            documents=[chunk["text"] for chunk in chunks],
            embeddings=embeddings,
            metadatas=metadatas,
        )

    return len(ids)


def delete_document_chunks(document_id: int) -> None:
    """Delete every chunk that belongs to one document."""
    with _collection() as collection:
        collection.delete(where={"document_id": document_id})


def query_chunks(
    question_embedding: list[float],
    user_id: int,
    document_id: int,
    top_k: int,
) -> list[dict]:
    """Return the closest chunks of one document owned by one user."""
    with _collection() as collection:
        result = collection.query(
            query_embeddings=[question_embedding],
            n_results=top_k,
            where={
                "$and": [
                    {"document_id": document_id},
                    {"user_id": user_id},
                ]
            },
            include=["documents", "metadatas", "distances"],
        )

    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]

    return [
        {
            "text": text,
            "filename": metadata.get("filename"),
            "chunk_index": metadata.get("chunk_index"),
            "page": metadata.get("page"),
            "distance": float(distance),
        }
        for text, metadata, distance in zip(documents, metadatas, distances)
    ]
