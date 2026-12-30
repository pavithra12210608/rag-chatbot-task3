"""
Central application settings.

Every value is read from environment variables or the ``.env`` file through
pydantic-settings. Nothing secret is hard-coded here: required secrets have no
default, so the application refuses to start when they are missing.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    app_name: str = "RAG Chatbot API"
    log_level: str = "INFO"

    # ------------------------------------------------------------------
    # MySQL (SQLAlchemy) - users, documents, sessions, messages
    # ------------------------------------------------------------------
    database_url: str

    # ------------------------------------------------------------------
    # Redis / Celery
    # ------------------------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"
    # Broker and result backend default to REDIS_URL when left empty.
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None

    # ------------------------------------------------------------------
    # JWT authentication
    # ------------------------------------------------------------------
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # ------------------------------------------------------------------
    # HTTP Basic authentication for /health
    # ------------------------------------------------------------------
    health_username: str
    health_password: str

    # ------------------------------------------------------------------
    # Gemini LLM
    # ------------------------------------------------------------------
    gemini_api_key: str
    gemini_model: str = "gemini-3.5-flash-lite"

    # ------------------------------------------------------------------
    # File storage
    # ------------------------------------------------------------------
    upload_dir: Path = Path("data/uploads")
    profile_picture_dir: Path = Path("data/profile_pictures")
    max_upload_size_mb: int = Field(default=25, gt=0)
    max_profile_picture_size_mb: int = Field(default=2, gt=0)
    # A PROCESSING document whose claim is older than this is considered
    # abandoned (worker crashed) and may be picked up again.
    processing_stale_seconds: int = Field(default=1800, gt=0)

    # ------------------------------------------------------------------
    # RAG / vector store
    # ------------------------------------------------------------------
    # "chroma" (default, stored on disk) or "pgvector" (PostgreSQL).
    vector_store: str = "chroma"
    chroma_persist_directory: Path = Path("data/chroma")
    chroma_collection_name: str = "rag_documents"

    embedding_model: str = "all-MiniLM-L6-v2"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k: int = 3
    history_messages: int = 6

    # Only needed when VECTOR_STORE=pgvector
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_db: str = "rag_chatbot"
    postgres_user: str = "postgres"
    postgres_password: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # Derived values
    # ------------------------------------------------------------------
    @property
    def broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def result_backend(self) -> str:
        return self.celery_result_backend or self.redis_url

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_profile_picture_size_bytes(self) -> int:
        return self.max_profile_picture_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
