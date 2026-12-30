"""
Sentence-transformer embeddings (reused from Task 2).

The model is loaded lazily on first use, so the API starts quickly and the
Celery worker loads it only once, when it processes its first document.
"""

from functools import lru_cache

from app.core.config import settings


@lru_cache(maxsize=1)
def get_embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(settings.embedding_model)


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Generate embeddings for a list of text chunks.
    """
    if not texts:
        return []

    embeddings = get_embedding_model().encode(
        texts,
        convert_to_numpy=True,
    )

    return embeddings.tolist()
