# core/middleware.py

# =========================== #
#        Standard Imports     #
# =========================== #
import time
import uuid
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
import redis.asyncio as redis

# =========================== #
#       Internal Imports      #
# =========================== #
from core.config import settings
from core.events import redis_pool
from core.logging import get_logger
from core.request_context import set_request_id

# =========================== #
#        Router Imports       #
# =========================== #
from fastapi import FastAPI, HTTPException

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

    def __init__(self, app: FastAPI):
        super().__init__(app)
        # Reuse global redis client
        self.redis_client = redis.Redis(connection_pool=redis_pool)

    async def dispatch(self, request: Request, call_next: callable) -> Response:
        if not settings.RATE_LIMIT_ENABLED or not redis_pool:
            return await call_next(request)

        client_ip = request.client.host
        key = f"rate_limit:{client_ip}"

        try:
            count = await self.redis_client.incr(key)
            if count == 1:
                await self.redis_client.expire(key, 60)  # 1 minute window

            if count > settings.RATE_LIMIT_PER_MINUTE:
                logger.warning(f"Rate limit exceeded for IP: {client_ip}")
                return JSONResponse(
                    status_code=429,
                    content={
                        "success": False,
                        "status": "error",
                        "code": 429,
                        "message": "Too Many Requests. Please slow down.",
                        "data": None,
                        "meta": {"ip": client_ip},
                    },
                )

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
            # Optional: return JSON response instead of raising
            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "status": "error",
                    "code": 500,
                    "message": "Internal Server Error",
                    "data": None,
                    "meta": {"error": str(e)},
                },
            )


# =========================== #
#       Request Context       #
# =========================== #

class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        set_request_id(request_id)  #  make it globally available to logs

        start_time = time.time()
        response = await call_next(request)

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
        allow_origins=[o for o in settings.CORS_ALLOWED_ORIGINS.split(",") if o],
        allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
        allow_methods=[m for m in settings.CORS_ALLOWED_METHODS.split(",") if m],
        allow_headers=[h for h in settings.CORS_ALLOWED_HEADERS.split(",") if h],
        max_age=settings.CORS_MAX_AGE,
    )

    # Logging Middleware
    app.add_middleware(LoggingMiddleware)
    # Request Context Middleware
    app.add_middleware(RequestContextMiddleware)

    # Rate Limiting Middleware (conditionally enabled)
    if settings.RATE_LIMIT_ENABLED:
        app.add_middleware(RateLimitMiddleware)
