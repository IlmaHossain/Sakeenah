"""SQLAlchemy ORM models. Importing this package registers every table on Base.metadata
(Alembic relies on that for autogenerate).
"""
from app.models.favorite import Favorite
from app.models.user import User
from app.models.verse import Verse, VerseTag

__all__ = ["Favorite", "User", "Verse", "VerseTag"]
