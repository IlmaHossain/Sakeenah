"""Logging setup and a request-logging middleware.

One line per log record: timestamp, level, logger, message. The request middleware logs
method, path, status and duration only -- never headers, bodies or tokens.
"""
import logging
import time

from fastapi import FastAPI, Request


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # httpx logs full request URLs at INFO; keep our own provider logs as the signal instead.
    logging.getLogger("httpx").setLevel(logging.WARNING)


def add_request_logging(app: FastAPI) -> None:
    logger = logging.getLogger("app.request")

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            logger.info(
                "%s %s -> %s (%.0f ms)",
                request.method,
                request.url.path,
                status_code,
                (time.perf_counter() - start) * 1000,
            )
