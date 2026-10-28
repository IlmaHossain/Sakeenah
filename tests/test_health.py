"""GET /health tests: basic auth handling and the database check."""
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


@pytest.fixture
def configured(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "health_username", "monitor")
    monkeypatch.setattr(settings, "health_password", "s3cret")


def test_health_ok_with_valid_credentials(configured):
    with TestClient(app) as client:
        r = client.get("/health", auth=("monitor", "s3cret"))
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}


@pytest.mark.parametrize("auth", [("monitor", "wrong"), ("other", "s3cret"), None])
def test_health_rejects_bad_or_missing_credentials(configured, auth):
    with TestClient(app) as client:
        r = client.get("/health", auth=auth)
    assert r.status_code == 401
    assert r.headers["WWW-Authenticate"] == "Basic"


def test_health_unavailable_when_not_configured(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "health_username", None)
    monkeypatch.setattr(settings, "health_password", None)
    with TestClient(app) as client:
        r = client.get("/health", auth=("monitor", "s3cret"))
    assert r.status_code == 503
