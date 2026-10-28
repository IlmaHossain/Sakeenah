"""Response schema for a verse.
"""
import uuid

from app.schemas.base import CamelModel


class VerseOut(CamelModel):
    id: uuid.UUID
    surah_number: int
    surah_name: str
    ayah_number: int
    arabic_text: str
    translation_en: str
