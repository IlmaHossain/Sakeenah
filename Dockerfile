# Sakeenah API container.
#   docker build -t sakeenah-api .
#   docker run --env-file .env -v "$PWD/secret:/app/secret:ro" -p 8000:8000 sakeenah-api
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Install dependencies first so this layer is cached until pyproject/uv.lock change.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./

ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
EXPOSE 8000

# Secrets (.env values, Firebase key) are supplied at run time, never baked into the image.
# Apply migrations with:  docker run ... sakeenah-api alembic upgrade head
# Shell form so $PORT (set by Render and similar hosts) is honoured; defaults to 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
