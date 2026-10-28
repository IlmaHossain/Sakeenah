"""Request/response schemas for POST /auth/google."""
import uuid

from app.schemas.base import CamelModel


class GoogleAuthRequest(CamelModel):
    id_token: str  # Firebase ID token from FirebaseAuth.instance.currentUser.getIdToken()


class UserOut(CamelModel):
    id: uuid.UUID
    name: str
    email: str
    photo_url: str | None = None


class AuthResponse(CamelModel):
    access_token: str
    user: UserOut
