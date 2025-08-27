# core/middleware.py

import time
import uuid
import redis.asyncio as redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from core.config import settings
from core.logging import get_logger
from core import events

# =========================== #
#       Logger & Redis        #
# =========================== #

logger = get_logger("middleware")


# =========================== #
#       Rate Limiting         #
# =========================== #

class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware to apply IP-based rate limiting.
    Limits requests per minute using Redis.
    """

    async def dispatch(self, request: Request, call_next: callable) -> Response:
        if not settings.RATE_LIMIT_ENABLED or not events.redis_pool:
            return await call_next(request)

        client_ip = request.client.host
        key = f"rate_limit:{client_ip}"

        async with redis.Redis(connection_pool=events.redis_pool) as redis_client:
            try:
                count = await redis_client.incr(key)
                if count == 1:
                    await redis_client.expire(key, 60)  # 1 minute window

                if count > settings.RATE_LIMIT_PER_MINUTE:
                    logger.warning(f"Rate limit exceeded for IP: {client_ip}")
                    raise HTTPException(status_code=429, detail="Too Many Requests")

            except redis.RedisError as e:
                logger.error(f"Redis rate limiting error: {e}")

        return await call_next(request)


# =========================== #
#       Request Logging       #
# =========================== #

class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware to log incoming requests and outgoing responses.
    """

    async def dispatch(self, request: Request, call_next: callable) -> Response:
        start_time = time.time()
        logger.info(f"Request: {request.method} {request.url.path}")

        try:
            response = await call_next(request)
            duration = time.time() - start_time
            logger.info(
                f"Response: {request.method} {request.url.path} "
                f"{response.status_code} ({duration:.2f}s)"
            )
            return response

        except Exception as e:
            logger.error(f"Exception during request: {e}", exc_info=True)
            raise


# =========================== #
#       Request Context       #
# =========================== #

class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        start_time = time.time()

        response = await call_next(request)

        # Add debugging headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-API-Version"] = "v1"

        process_time = (time.time() - start_time) * 1000
        response.headers["X-Execution-Time"] = f"{process_time:.2f}ms"

        return response
    

# =========================== #
#     Apply All Middleware    #
# =========================== #

def add_middlewares(app: FastAPI):
    """
    Adds CORS, Logging, and Rate Limit middlewares to the FastAPI app.
    """

    # CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ALLOWED_ORIGINS.split(","),
        allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
        allow_methods=settings.CORS_ALLOWED_METHODS.split(","),
        allow_headers=settings.CORS_ALLOWED_HEADERS.split(","),
        max_age=settings.CORS_MAX_AGE,
    )

    # Logging Middleware
    app.add_middleware(LoggingMiddleware)
    # Request Context Middleware
    app.add_middleware(RequestContextMiddleware)

    # Rate Limiting Middleware (conditionally enabled)
    if settings.RATE_LIMIT_ENABLED:
        app.add_middleware(RateLimitMiddleware)
