"""
Celery application using Redis as the message broker.

Start a worker with:
    Windows:      celery -A app.workers.celery_app worker --pool=solo --loglevel=info
    Linux / Mac:  celery -A app.workers.celery_app worker --loglevel=info
"""

from celery import Celery

from app.core.config import settings


celery_app = Celery(
    "rag_chatbot",
    broker=settings.broker_url,
    backend=settings.result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    # Acknowledge after the task finishes so a crashed worker does not lose it.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # Embedding is CPU heavy: take one document at a time.
    worker_prefetch_multiplier=1,
    task_track_started=True,
    result_expires=60 * 60 * 24,
    broker_connection_retry_on_startup=True,
)

# Lets "celery -A app.workers.celery_app worker" find the app.
app = celery_app
