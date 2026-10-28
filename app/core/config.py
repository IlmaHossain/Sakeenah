"""Application settings, loaded from environment variables / the .env file.

Use get_settings() everywhere; it is cached so .env is parsed once.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    # Local dev: path to the service-account JSON. On Google Cloud (Cloud Run) leave unset and the
    # runtime's own service account is used (Application Default Credentials), so no key file is needed.
    firebase_service_account_key_path: str | None = None
    firebase_project_id: str | None = None
    jwt_secret: str
    # Origins allowed by CORS (Flutter web dev). JSON list in .env, e.g. ["http://localhost:5000"]
    allowed_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5000",
        "http://localhost:8080",
    ]
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 180  # a few hours for v1; refresh tokens are future work
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-20b"  # check Groq's current free models if this is retired
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    openrouter_api_key: str | None = None
    openrouter_model: str = "google/gemma-4-31b-it:free"  # free models change often; check OpenRouter
    # Basic auth for GET /health. If either is unset the endpoint returns 503 (never open).
    health_username: str | None = None
    health_password: str | None = None

    @property
    def sqlalchemy_url(self) -> str:
        # Use the psycopg (v3) driver regardless of how the URL was written.
        url = self.database_url
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
