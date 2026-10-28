"""Auth endpoint: exchange a Firebase ID token for this API's access token."""
from fastapi import APIRouter, Depends

from app.api.deps import get_auth_service
from app.schemas.auth import AuthResponse, GoogleAuthRequest
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/google", response_model=AuthResponse)
def google_sign_in(body: GoogleAuthRequest, service: AuthService = Depends(get_auth_service)):
    return service.sign_in_with_firebase(body.id_token)
