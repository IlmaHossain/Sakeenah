"""Verse and VerseTag models.

Verse holds verified Quran text (Arabic + translation) loaded by the seed script; the AI
never writes this. VerseTag links a verse to a feeling label (e.g. 'restless').
"""
import uuid

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Verse(Base):
    __tablename__ = "verses"
    __table_args__ = (UniqueConstraint("surah_number", "ayah_number"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    surah_number: Mapped[int] = mapped_column(Integer, nullable=False)
    surah_name: Mapped[str] = mapped_column(String, nullable=False)
    ayah_number: Mapped[int] = mapped_column(Integer, nullable=False)
    arabic_text: Mapped[str] = mapped_column(Text, nullable=False)
    translation_en: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)


class VerseTag(Base):
    __tablename__ = "verse_tags"

    verse_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("verses.id", ondelete="CASCADE"), primary_key=True
    )
    feeling_label: Mapped[str] = mapped_column(String, primary_key=True)
