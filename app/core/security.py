"""Authentication and authorization primitives.

- Firebase Admin SDK init + verification of the Firebase ID token the Flutter app sends.
- Our own short-lived JWT (issued after Firebase verification) used as the API bearer token.
- get_current_user: the single dependency every protected route uses. It rejects missing,
  malformed or expired tokens with 401. Routes then scope all data queries to the user it
  returns (see "Authorization" in the build prompt).
"""
import logging
import uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone

import firebase_admin
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models import User
from app.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)

# auto_error=False so we can return a proper 401 (HTTPBearer defaults to 403).
bearer_scheme = HTTPBearer(auto_error=False)


def init_firebase() -> None:
    """Initialise firebase_admin once, at app startup."""
    if firebase_admin._apps:
        return
    settings = get_settings()
    key_path = settings.firebase_service_account_key_path
    options = {"projectId": settings.firebase_project_id} if settings.firebase_project_id else None
    if key_path and Path(key_path).exists():
        cred = credentials.Certificate(key_path)  # local dev: downloaded service-account key
    else:
        logger.warning(
            "Firebase service-account key not found (path=%r, project_id=%r); "
            "falling back to Application Default Credentials",
            key_path, settings.firebase_project_id,
        )
        cred = credentials.ApplicationDefault()  # Cloud Run etc.: the runtime's service account
    firebase_admin.initialize_app(cred, options)


def verify_firebase_token(id_token: str) -> dict:
    """Return the verified Firebase claims (uid, email, name, picture) or raise 401."""
    try:
        return firebase_auth.verify_id_token(id_token)
    except (ValueError, firebase_auth.InvalidIdTokenError,
            firebase_auth.ExpiredIdTokenError, firebase_auth.RevokedIdTokenError) as exc:
        logger.warning("Firebase token rejected: %s: %s", type(exc).__name__, exc)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid Firebase ID token")
    except firebase_auth.CertificateFetchError as exc:
        logger.error("Could not fetch Firebase certificates: %s", exc)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Auth provider unavailable")


def create_access_token(user_id: uuid.UUID) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the Bearer token to a User row, or raise 401."""
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    settings = get_settings()
    try:
        payload = jwt.decode(
            credentials.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized
    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise unauthorized
    return user
