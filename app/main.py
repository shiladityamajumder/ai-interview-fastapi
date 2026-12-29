from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

import app.accounts.api
import app.cvs.api
import app.interviews.api
import app.jobs.api
from app.config import get_settings
from app.db import SessionLocal, engine
from app.errors import PROBLEM_RESPONSE, add_error_handlers
from app.middleware import RequestMiddleware
from app.observability import (
    TASKS_OLDEST,
    TASKS_WAITING,
    configure_logging,
)
from app.queue import backlog
from app.ratelimit import limit, redis

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await redis.aclose()
    await engine.dispose()


async def _limit_client(request: Request) -> None:
    await limit("api", app.accounts.api.client_address(request), 600, 60)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, json=settings.is_production)
    api = FastAPI(
        title="AI Interview API",
        version="1.0.0",
        description="Errors use the RFC 9457 `application/problem+json` format.",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    add_error_handlers(api)
    api.add_middleware(RequestMiddleware)

    v1 = APIRouter(
        prefix="/api/v1",
        dependencies=[Depends(_limit_client)],
        responses={"4XX": PROBLEM_RESPONSE, 422: PROBLEM_RESPONSE},
    )
    v1.include_router(app.accounts.api.router)
    v1.include_router(app.jobs.api.router)
    v1.include_router(app.cvs.api.router)
    v1.include_router(app.interviews.api.router)
    v1.include_router(app.interviews.api.recruiter_router)
    api.include_router(v1)

    # These are for the network inside, so the proxy must not publish them.
    @api.get("/health/live", include_in_schema=False)
    async def live() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/health/ready", include_in_schema=False)
    async def ready() -> JSONResponse:
        try:
            async with SessionLocal() as db:
                await db.execute(text("SELECT 1"))
            await redis.ping()
        except Exception:
            logger.warning("not_ready", exc_info=True)
            return JSONResponse({"status": "unavailable"}, 503)
        return JSONResponse({"status": "ok"})

    @api.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        # Measured here rather than in the worker, so that it still works when none is running.
        try:
            waiting, oldest = await backlog()
            TASKS_WAITING.set(waiting)
            TASKS_OLDEST.set(oldest)
        except Exception:
            logger.warning("backlog_unknown", exc_info=True)
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    api.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "web", html=True))
    return api
