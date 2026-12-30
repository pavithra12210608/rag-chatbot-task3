#!/bin/sh
set -e

# MySQL is "healthy" before this starts (depends_on), but retry a few times
# in case it is still finishing its first-time initialisation.
attempt=1
until alembic upgrade head; do
    if [ "$attempt" -ge 10 ]; then
        echo "Database migrations failed after $attempt attempts." >&2
        exit 1
    fi
    echo "Migration attempt $attempt failed - retrying in 3s..."
    attempt=$((attempt + 1))
    sleep 3
done

echo "Database is up to date. Starting FastAPI on port 8000..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
