"""POST /verses/search tests with a fake AI provider: no network or API keys needed."""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.api.deps import get_ai_classifier
from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models import User
from app.repositories.user_repository import UserRepository
from app.services.ai_providers.base import AiProvider, AiProviderError, parse_feeling
from app.services.taxonomy import FEELING_TAXONOMY


class FakeProvider(AiProvider):
    name = "fake"

    def __init__(self, label=None, error=False):
        self.label, self.error, self.calls = label, error, 0

    async def classify_feeling(self, text, taxonomy):
        self.calls += 1
        if self.error:
            raise AiProviderError("boom")
        return self.label


@pytest.fixture
def auth():
    tag = uuid.uuid4().hex[:8]
    with SessionLocal() as db:
        user = UserRepository(db).upsert_by_firebase_uid(f"s-{tag}", f"s-{tag}@test.local", "S", None)
        uid = user.id
    yield {"Authorization": f"Bearer {create_access_token(uid)}"}
    app.dependency_overrides.clear()
    with SessionLocal() as db:
        db.execute(delete(User).where(User.id == uid))
        db.commit()


def search(provider, text, headers):
    app.dependency_overrides[get_ai_classifier] = lambda: provider
    with TestClient(app) as client:
        return client.post("/verses/search", json={"text": text}, headers=headers)


def test_free_text_uses_ai_label_and_returns_db_verses(auth):
    fake = FakeProvider("restless")
    r = search(fake, "my mind will not settle tonight", auth)
    assert r.status_code == 200 and fake.calls == 1
    body = r.json()
    assert body["feelingLabel"] == "restless"
    tagged = {(13, 28), (20, 2), (94, 6)}
    assert tagged <= {(v["surahNumber"], v["ayahNumber"]) for v in body["verses"]}


def test_chip_tap_skips_ai(auth):
    fake = FakeProvider(error=True)
    r = search(fake, "Grateful", auth)
    assert r.status_code == 200 and fake.calls == 0
    assert r.json()["feelingLabel"] == "grateful"


def test_broadens_when_few_tagged_matches(auth):
    r = search(FakeProvider("lonely"), "I feel lonely", auth)
    assert r.status_code == 200 and len(r.json()["verses"]) > 0


def test_provider_failure_is_503_not_empty(auth):
    assert search(FakeProvider(error=True), "I feel off", auth).status_code == 503


def test_requires_auth():
    with TestClient(app) as client:
        assert client.post("/verses/search", json={"text": "x"}).status_code == 401


def test_parse_feeling_only_accepts_taxonomy_labels():
    assert parse_feeling(" Lonely.\n", FEELING_TAXONOMY) == "lonely"
    for bad in ("sad", "anxious or lonely", "write a verse", ""):
        with pytest.raises(AiProviderError):
            parse_feeling(bad, FEELING_TAXONOMY)
