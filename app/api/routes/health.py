"""Health endpoint for uptime monitoring, protected by HTTP Basic auth (HEALTH_USERNAME/PASSWORD)."""
import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

# auto_error=False so we control the response (and refuse when credentials aren't configured).
basic_scheme = HTTPBasic(auto_error=False)


def require_health_auth(credentials: HTTPBasicCredentials | None = Depends(basic_scheme)) -> None:
    settings = get_settings()
    if not settings.health_username or not settings.health_password:
        logger.warning("Health check rejected: HEALTH_USERNAME/HEALTH_PASSWORD not configured")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Health check not configured")
    # Compare both fields every time (bytes, constant-time) so timing doesn't leak which was wrong.
    username_ok = credentials is not None and secrets.compare_digest(
        credentials.username.encode(), settings.health_username.encode()
    )
    password_ok = credentials is not None and secrets.compare_digest(
        credentials.password.encode(), settings.health_password.encode()
    )
    if not (username_ok and password_ok):
        logger.warning("Health check rejected: invalid or missing credentials")
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )


@router.get("/health", dependencies=[Depends(require_health_auth)])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Health check: database unavailable")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "error", "database": "unavailable"},
        )
    logger.info("Health check passed: database ok")
    return {"status": "ok", "database": "ok"}
