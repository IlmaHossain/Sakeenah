"""Favorite queries. Part of the repository layer: the only place favorite SQL lives.

HARD RULE: every query here is scoped by user_id inside the SQL itself. There is no
"fetch by id, then check ownership" path, so a row belonging to another user can never
be returned, modified or deleted -- it simply looks like it doesn't exist.
"""
import uuid

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Favorite


class FavoriteRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_for_user(self, user_id: uuid.UUID) -> list[Favorite]:
        stmt = (
            select(Favorite)
            .where(Favorite.user_id == user_id)
            .order_by(Favorite.saved_at.desc())
        )
        return list(self.db.scalars(stmt))

    def get_or_create(
        self, user_id: uuid.UUID, verse_id: uuid.UUID, feeling_label: str | None
    ) -> tuple[Favorite, bool]:
        """Return (favorite, created). Idempotent for the same user/verse/feeling."""
        inserted_id = self.db.scalar(
            insert(Favorite)
            .values(user_id=user_id, verse_id=verse_id, feeling_label=feeling_label)
            .on_conflict_do_nothing()
            .returning(Favorite.id)
        )
        self.db.commit()
        favorite = self.db.scalars(
            select(Favorite).where(
                Favorite.user_id == user_id,
                Favorite.verse_id == verse_id,
                Favorite.feeling_label.is_not_distinct_from(feeling_label),
            )
        ).one()
        return favorite, inserted_id is not None

    def delete_for_user(self, user_id: uuid.UUID, favorite_id: uuid.UUID) -> bool:
        """Delete only if it belongs to user_id. False means 'not found' (or not yours)."""
        result = self.db.execute(
            delete(Favorite).where(Favorite.id == favorite_id, Favorite.user_id == user_id)
        )
        self.db.commit()
        return result.rowcount > 0
