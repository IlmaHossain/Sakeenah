"""FastAPI application entry point: logging, CORS, Firebase init at startup, and routers.
Run with: uv run uvicorn app.main:app --reload   (interactive docs at /docs)
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, favorites, health, verses
from app.core.config import get_settings
from app.core.logging import add_request_logging, setup_logging
from app.core.security import init_firebase

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_firebase()
    yield


app = FastAPI(title="Sakeenah API", lifespan=lifespan)

# Explicit origins only (no wildcard). Configure with ALLOWED_ORIGINS in .env.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
add_request_logging(app)

app.include_router(auth.router)
app.include_router(verses.router)
app.include_router(favorites.router)
app.include_router(health.router)


@app.get("/")
async def root():
    return {"message": "Sakeenah API"}
