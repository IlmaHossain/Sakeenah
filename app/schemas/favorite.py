"""Request/response schemas for the /favorites endpoints."""
import uuid
from datetime import datetime

from app.schemas.base import CamelModel
from app.schemas.verse import VerseOut


class FavoriteCreate(CamelModel):
    verse_id: uuid.UUID
    feeling_label: str | None = None  # None / "general" = saved from the Home defaults


class FavoriteOut(CamelModel):
    id: uuid.UUID
    verse: VerseOut
    feeling_label: str | None
    saved_at: datetime
