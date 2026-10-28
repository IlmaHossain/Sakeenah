"""Verse endpoints. Every route requires a valid access token (router-level dependency)."""
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_verse_service
from app.core.security import get_current_user
from app.schemas.search import SearchRequest, SearchResponse
from app.schemas.verse import VerseOut
from app.services.ai_providers.base import AiProviderError
from app.services.verse_service import VerseService

router = APIRouter(
    prefix="/verses", tags=["verses"], dependencies=[Depends(get_current_user)]
)


@router.get("/default", response_model=list[VerseOut])
def default_verses(service: VerseService = Depends(get_verse_service)):
    return service.get_default_verses()


@router.post("/search", response_model=SearchResponse)
async def search_verses(body: SearchRequest, service: VerseService = Depends(get_verse_service)):
    try:
        label, verses = await service.search(body.text)
    except AiProviderError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Feeling classifier unavailable")
    return SearchResponse(feeling_label=label, verses=verses)
