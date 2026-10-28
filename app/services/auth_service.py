"""Sign-in flow: verify the Firebase ID token -> upsert the user -> issue our own JWT."""
from fastapi import HTTPException, status

from app.core.security import create_access_token, verify_firebase_token
from app.repositories.user_repository import UserRepository
from app.schemas.auth import AuthResponse, UserOut


class AuthService:
    def __init__(self, users: UserRepository):
        self.users = users

    def sign_in_with_firebase(self, id_token: str) -> AuthResponse:
        claims = verify_firebase_token(id_token)
        email = claims.get("email")
        if not email:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token has no email")
        user = self.users.upsert_by_firebase_uid(
            firebase_uid=claims["uid"],
            email=email,
            name=claims.get("name") or email.split("@")[0],
            photo_url=claims.get("picture"),
            email_verified=bool(claims.get("email_verified")),
        )
        return AuthResponse(
            access_token=create_access_token(user.id),
            user=UserOut.model_validate(user),
        )
