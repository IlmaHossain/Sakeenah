"""Favorites tests, including the authorization boundary between two different users.

These run against the configured database with throwaway users that are deleted
afterwards (favorites cascade). No network/AI/Firebase access is needed: we mint our
own JWTs directly.
"""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models import User, Verse
from app.repositories.user_repository import UserRepository


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def two_users():
    tag = uuid.uuid4().hex[:8]
    with SessionLocal() as db:
        repo = UserRepository(db)
        a = repo.upsert_by_firebase_uid(f"t-a-{tag}", f"a-{tag}@test.local", "A", None)
        b = repo.upsert_by_firebase_uid(f"t-b-{tag}", f"b-{tag}@test.local", "B", None)
        ids = [a.id, b.id]
    yield tuple({"Authorization": f"Bearer {create_access_token(i)}"} for i in ids)
    with SessionLocal() as db:
        db.execute(delete(User).where(User.id.in_(ids)))
        db.commit()


@pytest.fixture
def verse_id():
    with SessionLocal() as db:
        return str(db.scalars(select(Verse.id).limit(1)).one())


def test_requires_auth(client):
    assert client.get("/favorites").status_code == 401
    assert client.get("/verses/default").status_code == 401


def test_add_list_delete_and_idempotent(client, two_users, verse_id):
    a, _ = two_users
    body = {"verseId": verse_id, "feelingLabel": "restless"}
    first = client.post("/favorites", json=body, headers=a)
    again = client.post("/favorites", json=body, headers=a)
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json()["id"] == again.json()["id"]
    # "general" and null are the same bucket, stored as NULL
    g1 = client.post("/favorites", json={"verseId": verse_id, "feelingLabel": "general"}, headers=a)
    g2 = client.post("/favorites", json={"verseId": verse_id}, headers=a)
    assert g1.json()["id"] == g2.json()["id"] and g1.json()["feelingLabel"] is None
    assert len(client.get("/favorites", headers=a).json()) == 2
    assert client.delete(f"/favorites/{first.json()['id']}", headers=a).status_code == 204
    assert len(client.get("/favorites", headers=a).json()) == 1


def test_unknown_verse_is_404(client, two_users):
    a, _ = two_users
    r = client.post("/favorites", json={"verseId": str(uuid.uuid4())}, headers=a)
    assert r.status_code == 404


def test_user_cannot_see_or_delete_another_users_favorite(client, two_users, verse_id):
    a, b = two_users
    fav = client.post("/favorites", json={"verseId": verse_id, "feelingLabel": "hopeful"}, headers=b).json()

    # A can't see B's favorite...
    assert client.get("/favorites", headers=a).json() == []
    # ...and deleting it returns 404 (not 403, not 204)...
    assert client.delete(f"/favorites/{fav['id']}", headers=a).status_code == 404
    # ...and it is still there for B.
    assert [f["id"] for f in client.get("/favorites", headers=b).json()] == [fav["id"]]
    # Deleting an id that never existed looks identical to the caller.
    assert client.delete(f"/favorites/{uuid.uuid4()}", headers=a).status_code == 404


def test_relogin_with_new_firebase_uid_relinks_by_verified_email():
    tag = uuid.uuid4().hex[:8]
    email = f"relink-{tag}@test.local"
    with SessionLocal() as db:
        repo = UserRepository(db)
        first = repo.upsert_by_firebase_uid(f"old-{tag}", email, "N", None, email_verified=True)
        second = repo.upsert_by_firebase_uid(f"new-{tag}", email, "N", None, email_verified=True)
        try:
            assert first.id == second.id and second.firebase_uid == f"new-{tag}"
            # an unverified email must NOT take over the existing account
            with pytest.raises(Exception):
                repo.upsert_by_firebase_uid(f"evil-{tag}", email, "X", None, email_verified=False)
        finally:
            db.rollback()
            db.execute(delete(User).where(User.email == email))
            db.commit()


def test_cors_allows_configured_origin_only():
    with TestClient(app) as client:
        ok = client.options(
            "/favorites",
            headers={"Origin": "http://localhost:5000", "Access-Control-Request-Method": "GET"},
        )
        bad = client.options(
            "/favorites",
            headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"},
        )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5000"
    assert "access-control-allow-origin" not in bad.headers
