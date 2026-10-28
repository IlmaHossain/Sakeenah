"""Favorites endpoints. Every route requires a valid access token and only ever
touches the current user's own rows.
"""
import uuid

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_favorites_service
from app.core.security import get_current_user
from app.models import User
from app.schemas.favorite import FavoriteCreate, FavoriteOut
from app.services.favorites_service import FavoritesService

router = APIRouter(prefix="/favorites", tags=["favorites"])


@router.get("", response_model=list[FavoriteOut])
def list_favorites(
    user: User = Depends(get_current_user),
    service: FavoritesService = Depends(get_favorites_service),
):
    return service.list(user.id)


@router.post("", response_model=FavoriteOut, status_code=status.HTTP_201_CREATED)
def add_favorite(
    body: FavoriteCreate,
    response: Response,
    user: User = Depends(get_current_user),
    service: FavoritesService = Depends(get_favorites_service),
):
    favorite, created = service.add(user.id, body.verse_id, body.feeling_label)
    if not created:
        response.status_code = status.HTTP_200_OK  # already saved: return existing row
    return favorite


@router.delete("/{favorite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_favorite(
    favorite_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: FavoritesService = Depends(get_favorites_service),
):
    service.remove(user.id, favorite_id)
