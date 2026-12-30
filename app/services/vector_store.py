"""
Vector store facade: selects ChromaDB or pgvector from VECTOR_STORE.

Both back-ends expose the same three functions, so the worker and the RAG
service never need to know which one is in use.
"""

from types import ModuleType

from app.core.config import settings


def _backend() -> ModuleType:
    name = settings.vector_store.strip().lower()

    if name == "chroma":
        from app.services import chroma_store

        return chroma_store

    if name == "pgvector":
        from app.services import pgvector_store

        return pgvector_store

    raise RuntimeError(
        f"Unknown VECTOR_STORE '{settings.vector_store}'. "
        "Use 'chroma' or 'pgvector'."
    )


def store_chunks(
    document_id: int,
    user_id: int,
    filename: str,
    chunks: list[dict],
    embeddings: list[list[float]],
) -> int:
    return _backend().store_chunks(
        document_id=document_id,
        user_id=user_id,
        filename=filename,
        chunks=chunks,
        embeddings=embeddings,
    )


def delete_document_chunks(document_id: int) -> None:
    _backend().delete_document_chunks(document_id)


def query_chunks(
    question_embedding: list[float],
    user_id: int,
    document_id: int,
    top_k: int,
) -> list[dict]:
    return _backend().query_chunks(
        question_embedding=question_embedding,
        user_id=user_id,
        document_id=document_id,
        top_k=top_k,
    )
