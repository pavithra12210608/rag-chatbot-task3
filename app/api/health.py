import hmac
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine


router = APIRouter(tags=["Health"])

logger = logging.getLogger("rag-chatbot.health")

health_security = HTTPBasic()


def check_redis() -> dict:
    import redis

    client = None

    try:
        client = redis.Redis.from_url(
            settings.broker_url,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        client.ping()
        return {"status": "up"}
    except Exception as error:
        # Do not log the exception text: it may contain the broker URL.
        logger.warning(
            "Redis health check failed: %s", error.__class__.__name__
        )
        return {"status": "down", "error": "Redis is not reachable."}
    finally:
        if client is not None:
            client.close()


def check_database() -> dict:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "up"}
    except Exception as error:
        logger.warning("Database health check failed: %s", error)
        return {"status": "down", "error": "MySQL is not reachable."}


@router.get("/health")
def health_check(
    credentials: Annotated[HTTPBasicCredentials, Depends(health_security)],
):
    username_valid = hmac.compare_digest(
        credentials.username.encode("utf-8"),
        settings.health_username.encode("utf-8"),
    )
    password_valid = hmac.compare_digest(
        credentials.password.encode("utf-8"),
        settings.health_password.encode("utf-8"),
    )

    if not (username_valid and password_valid):
        raise HTTPException(
            status_code=401,
            detail="Invalid health-check credentials.",
            headers={"WWW-Authenticate": "Basic"},
        )

    checks = {
        "database": check_database(),
        "redis": check_redis(),
    }

    healthy = all(check["status"] == "up" for check in checks.values())

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "healthy" if healthy else "unhealthy",
            **checks,
        },
    )
