"""
PostgreSQL + pgvector vector store (reused from Task 2).

Used when ``VECTOR_STORE=pgvector``. The ``document_chunks`` table and the
``vector`` extension are created automatically, so no manual SQL is needed.
"""

from app.core.config import settings


_schema_ready = False


def get_connection():
    import psycopg
    from pgvector.psycopg import register_vector

    if not settings.postgres_password:
        raise RuntimeError(
            "POSTGRES_PASSWORD must be set when VECTOR_STORE=pgvector."
        )

    conn = psycopg.connect(
        dbname=settings.postgres_db,
        user=settings.postgres_user,
        host=settings.postgres_host,
        port=settings.postgres_port,
        password=settings.postgres_password,
    )

    _ensure_schema(conn)
    register_vector(conn)

    return conn


def _ensure_schema(conn) -> None:
    global _schema_ready

    if _schema_ready:
        return

    with conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS document_chunks (
                id BIGSERIAL PRIMARY KEY,
                document_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                chunk_text TEXT NOT NULL,
                embedding_vector vector(384)
            )
            """
        )
        cur.execute(
            "ALTER TABLE document_chunks "
            "ADD COLUMN IF NOT EXISTS page INTEGER"
        )
        # Chunks written before this column existed have user_id NULL. They
        # are never returned by query_chunks(); reprocessing the document
        # (delete + re-store by document_id) replaces them.
        cur.execute(
            "ALTER TABLE document_chunks "
            "ADD COLUMN IF NOT EXISTS user_id INTEGER"
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS document_chunks_document_user_idx "
            "ON document_chunks (document_id, user_id)"
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS document_chunks_document_id_idx "
            "ON document_chunks (document_id)"
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS document_chunks_embedding_hnsw_idx "
            "ON document_chunks USING hnsw "
            "(embedding_vector vector_cosine_ops)"
        )

    conn.commit()
    _schema_ready = True


def store_chunks(
    document_id: int,
    user_id: int,
    filename: str,
    chunks: list[dict],
    embeddings: list[list[float]],
) -> int:
    """
    Store document chunks and their embeddings in PostgreSQL.
    """
    if len(chunks) != len(embeddings):
        raise ValueError(
            "Number of chunks and embeddings must be the same."
        )

    stored_count = 0

    with get_connection() as conn:
        with conn.cursor() as cur:
            for index, (chunk, embedding) in enumerate(
                zip(chunks, embeddings)
            ):
                cur.execute(
                    """
                    INSERT INTO document_chunks
                    (document_id, user_id, filename, chunk_index, chunk_text,
                     embedding_vector, page)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        document_id,
                        user_id,
                        filename,
                        index,
                        chunk["text"],
                        embedding,
                        chunk.get("page"),
                    ),
                )
                stored_count += 1

        conn.commit()

    return stored_count


def delete_document_chunks(document_id: int) -> None:
    """
    Delete all PostgreSQL chunks for a document.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM document_chunks WHERE document_id = %s",
                (document_id,),
            )

        conn.commit()


def query_chunks(
    question_embedding: list[float],
    user_id: int,
    document_id: int,
    top_k: int,
) -> list[dict]:
    """
    pgvector cosine-distance search restricted to one document of one user.

    Both filters are applied in SQL, matching the Chroma back-end.
    """
    question_vector = "[" + ",".join(map(str, question_embedding)) + "]"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT chunk_text, filename, chunk_index, page,
                       embedding_vector <=> %s::vector AS distance
                FROM document_chunks
                WHERE document_id = %s
                  AND user_id = %s
                  AND embedding_vector IS NOT NULL
                ORDER BY embedding_vector <=> %s::vector
                LIMIT %s
                """,
                (
                    question_vector,
                    document_id,
                    user_id,
                    question_vector,
                    top_k,
                ),
            )
            rows = cur.fetchall()

    return [
        {
            "text": row[0],
            "filename": row[1],
            "chunk_index": row[2],
            "page": row[3],
            "distance": float(row[4]),
        }
        for row in rows
    ]
