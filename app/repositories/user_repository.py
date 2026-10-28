"""User queries. Part of the repository layer: the only place user SQL lives."""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id))

    def get_by_firebase_uid(self, firebase_uid: str) -> User | None:
        return self.db.scalar(select(User).where(User.firebase_uid == firebase_uid))

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email))

    def upsert_by_firebase_uid(
        self,
        firebase_uid: str,
        email: str,
        name: str,
        photo_url: str | None,
        email_verified: bool = False,
    ) -> User:
        """Create the user on first sign-in, refresh profile fields on later ones.

        If no row has this firebase_uid but one has the same email (e.g. the Firebase
        account was deleted and recreated), re-link that row to the new firebase_uid
        instead of violating the unique email constraint. Only done when the provider
        marks the email as verified, so an unverified email can't take over an account.
        """
        user = self.get_by_firebase_uid(firebase_uid)
        if user is None and email_verified:
            user = self.get_by_email(email)
        if user is None:
            user = User(firebase_uid=firebase_uid, email=email, name=name, photo_url=photo_url)
            self.db.add(user)
        else:
            user.firebase_uid = firebase_uid
            user.email = email
            user.name = name
            user.photo_url = photo_url
        self.db.commit()
        return user
