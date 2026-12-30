import logging

from fastapi import FastAPI

from app.api import auth, chat, documents, health, sessions
from app.core.config import settings


logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


app = FastAPI(
    title=settings.app_name,
    description=(
        "Authenticated Retrieval-Augmented Generation API using FastAPI, "
        "MySQL, Celery + Redis background processing, a vector database "
        "and Gemini (with streaming answers)."
    ),
    version="3.0.0",
    swagger_ui_parameters={"persistAuthorization": True},
)


# Make sure local storage folders exist (they are volumes in Docker).
for directory in (
    settings.upload_dir,
    settings.profile_picture_dir,
    settings.chroma_persist_directory,
):
    directory.mkdir(parents=True, exist_ok=True)


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(sessions.router)
app.include_router(chat.router)
