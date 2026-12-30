FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/data/hf_cache

WORKDIR /app

# CPU-only PyTorch keeps the image much smaller than the default CUDA build.
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch

COPY requirements.txt .
RUN pip install -r requirements.txt

# Application code (.env is excluded by .dockerignore - settings come from
# the environment at runtime, never from the image).
COPY app ./app
COPY alembic ./alembic
COPY tests ./tests
COPY pytest.ini .
COPY alembic.ini .
COPY docker/entrypoint-api.sh /usr/local/bin/entrypoint-api.sh
RUN sed -i 's/\r$//' /usr/local/bin/entrypoint-api.sh \
    && chmod +x /usr/local/bin/entrypoint-api.sh \
    && mkdir -p data/uploads data/profile_pictures data/chroma data/hf_cache \
    && useradd --create-home --uid 1000 appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# Default command = API. The worker service overrides it in docker-compose.yml.
CMD ["/usr/local/bin/entrypoint-api.sh"]
