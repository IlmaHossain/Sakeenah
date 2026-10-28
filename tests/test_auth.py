"""POST /auth/google tests with Firebase token verification mocked (no network/Firebase)."""
import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db.session import SessionLocal
from app.main import app
from app.models import User


@pytest.fixture
def uid():
    value = f"auth-{uuid.uuid4().hex[:8]}"
    yield value
    with SessionLocal() as db:
        db.execute(delete(User).where(User.firebase_uid == value))
        db.commit()


def fake_claims(uid, **overrides):
    claims = {
        "uid": uid,
        "email": f"{uid}@test.local",
        "email_verified": True,
        "name": "Test User",
        "picture": "http://example.com/p.png",
    }
    return {**claims, **overrides}


def sign_in(monkeypatch, claims_or_exc):
    def fake_verify(token):
        if isinstance(claims_or_exc, Exception):
            raise claims_or_exc
        return claims_or_exc

    monkeypatch.setattr("app.services.auth_service.verify_firebase_token", fake_verify)
    with TestClient(app) as client:
        return client, client.post("/auth/google", json={"idToken": "whatever"})


def test_sign_in_returns_token_and_user_and_token_works(monkeypatch, uid):
    client, r = sign_in(monkeypatch, fake_claims(uid))
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["email"] == f"{uid}@test.local"
    assert body["user"]["photoUrl"] == "http://example.com/p.png"
    headers = {"Authorization": f"Bearer {body['accessToken']}"}
    assert client.get("/favorites", headers=headers).status_code == 200


def test_signing_in_twice_returns_same_user(monkeypatch, uid):
    _, first = sign_in(monkeypatch, fake_claims(uid))
    _, second = sign_in(monkeypatch, fake_claims(uid, name="New Name"))
    assert first.json()["user"]["id"] == second.json()["user"]["id"]
    assert second.json()["user"]["name"] == "New Name"


def test_invalid_firebase_token_is_401(monkeypatch):
    exc = HTTPException(401, "Invalid Firebase ID token")
    _, r = sign_in(monkeypatch, exc)
    assert r.status_code == 401 and "accessToken" not in r.json()


def test_token_without_email_is_401(monkeypatch, uid):
    _, r = sign_in(monkeypatch, fake_claims(uid, email=None))
    assert r.status_code == 401


def test_garbage_and_expired_bearer_tokens_are_401():
    import jwt
    from datetime import datetime, timedelta, timezone

    from app.core.config import get_settings

    s = get_settings()
    expired = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        s.jwt_secret,
        algorithm=s.jwt_algorithm,
    )
    with TestClient(app) as client:
        for token in ("garbage", expired):
            r = client.get("/favorites", headers={"Authorization": f"Bearer {token}"})
            assert r.status_code == 401
