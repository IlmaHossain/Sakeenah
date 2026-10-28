"""Favorite model: a user's saved verse, grouped by the feeling it was saved under
(NULL feeling_label = saved from the Home defaults).
"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.verse import Verse


class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (
        Index(
            "uq_favorites_user_verse_feeling",
            "user_id",
            "verse_id",
            "feeling_label",
            unique=True,
            postgresql_nulls_not_distinct=True,  # null feeling counts as one value
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    verse_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("verses.id", ondelete="CASCADE"), nullable=False
    )
    feeling_label: Mapped[str | None] = mapped_column(String)
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    verse: Mapped[Verse] = relationship(lazy="joined")
