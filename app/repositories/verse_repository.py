"""Verse queries. Part of the repository layer: the only place verse SQL lives.
"""
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Verse, VerseTag


class VerseRepository:
    def __init__(self, db: Session):
        self.db = db

    def random_tagged(self, limit: int) -> list[Verse]:
        """Random verses drawn from the tagged (curated) seed set."""
        tagged_ids = select(VerseTag.verse_id).distinct()
        stmt = (
            select(Verse)
            .where(Verse.id.in_(tagged_ids))
            .order_by(func.random())
            .limit(limit)
        )
        return list(self.db.scalars(stmt))

    def exists(self, verse_id: uuid.UUID) -> bool:
        return self.db.scalar(select(Verse.id).where(Verse.id == verse_id)) is not None

    def by_feeling(self, label: str, limit: int) -> list[Verse]:
        """Verses tagged with `label`, in Quran order."""
        stmt = (
            select(Verse)
            .join(VerseTag, VerseTag.verse_id == Verse.id)
            .where(VerseTag.feeling_label == label)
            .order_by(Verse.surah_number, Verse.ayah_number)
            .limit(limit)
        )
        return list(self.db.scalars(stmt))

    def search_translation(
        self, terms: list[str], exclude_ids: list[uuid.UUID], limit: int
    ) -> list[Verse]:
        """Broad fallback: verses whose English translation mentions any term."""
        if not terms or limit <= 0:
            return []
        stmt = (
            select(Verse)
            .where(or_(*[Verse.translation_en.ilike(f"%{_escape_like(t)}%") for t in terms]))
            .where(Verse.id.notin_(exclude_ids))
            .order_by(Verse.surah_number, Verse.ayah_number)
            .limit(limit)
        )
        return list(self.db.scalars(stmt))


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
