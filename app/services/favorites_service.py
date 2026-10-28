"""Favorites business logic: normalising feeling labels and validating the verse exists."""
import uuid

from fastapi import HTTPException, status

from app.models import Favorite
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.verse_repository import VerseRepository


def _normalize_feeling(label: str | None) -> str | None:
    """'general', blank and null all mean 'not from a search' and are stored as NULL."""
    if label is None:
        return None
    label = label.strip().lower()
    return None if label in ("", "general") else label


class FavoritesService:
    def __init__(self, favorites: FavoriteRepository, verses: VerseRepository):
        self.favorites = favorites
        self.verses = verses

    def list(self, user_id: uuid.UUID) -> list[Favorite]:
        return self.favorites.list_for_user(user_id)

    def add(
        self, user_id: uuid.UUID, verse_id: uuid.UUID, feeling_label: str | None
    ) -> tuple[Favorite, bool]:
        if not self.verses.exists(verse_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Verse not found")
        return self.favorites.get_or_create(
            user_id, verse_id, _normalize_feeling(feeling_label)
        )

    def remove(self, user_id: uuid.UUID, favorite_id: uuid.UUID) -> None:
        # 404 (not 403) for someone else's favorite: don't reveal that the id exists.
        if not self.favorites.delete_for_user(user_id, favorite_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Favorite not found")
