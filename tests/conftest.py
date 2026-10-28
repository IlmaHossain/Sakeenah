"""Pytest bootstrap: point the whole app at a local throwaway test database.

This runs before any app module is imported. `.env.test` is loaded into the process
environment, so its DATABASE_URL takes precedence over the one in `.env` (all other
settings still come from `.env`). Tests refuse to run against anything that isn't local,
so they can never touch the real (Supabase) database.
The test DB is migrated and seeded once per session.
"""
import os
from pathlib import Path
from urllib.parse import urlparse

import pytest
from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parents[1]
_env_test = _ROOT / ".env.test"
if not _env_test.exists():
    pytest.exit(
        ".env.test is missing. Create it with DATABASE_URL for the local test DB and start it "
        "(docker compose -f docker-compose.test.yml up -d).",
        returncode=2,
    )
load_dotenv(_env_test, override=True)

if urlparse(os.environ.get("DATABASE_URL", "")).hostname not in ("localhost", "127.0.0.1"):
    pytest.exit("DATABASE_URL in .env.test must point to a local database.", returncode=2)


@pytest.fixture(scope="session", autouse=True)
def _migrated_and_seeded_test_db():
    from alembic import command
    from alembic.config import Config

    from app.db.seed import seed

    command.upgrade(Config(str(_ROOT / "alembic.ini")), "head")
    seed()
