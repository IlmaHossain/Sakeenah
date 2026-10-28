"""FastAPI dependency wiring: builds services (and their repositories) for each request."""
from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.user_repository import UserRepository
from app.repositories.verse_repository import VerseRepository
from app.services.auth_service import AuthService
from app.services.favorites_service import FavoritesService
from app.services.ai_providers.base import AiProvider
from app.services.ai_providers.fallback import build_classifier
from app.services.verse_service import VerseService


def get_ai_classifier() -> AiProvider:
    """The classifier used by search: the provider fallback chain. Overridden in tests."""
    return build_classifier(get_settings())


def get_verse_service(
    db: Session = Depends(get_db), classifier: AiProvider = Depends(get_ai_classifier)
) -> VerseService:
    return VerseService(VerseRepository(db), classifier)


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db))


def get_favorites_service(db: Session = Depends(get_db)) -> FavoritesService:
    return FavoritesService(FavoriteRepository(db), VerseRepository(db))
