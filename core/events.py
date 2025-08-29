# core/events.py

# =========================== #
#        Standard Imports     #
# =========================== #
from fastapi import FastAPI
import redis.asyncio as redis

# =========================== #
#       Internal Imports      #
# =========================== #
from core.config import settings
from core.database import engine
from core.logging import get_logger


# Initialize module-specific logger
logger = get_logger("events")


# =========================== #
#         Global Vars         #
# =========================== #
redis_pool: redis.ConnectionPool | None = None

# =========================== #
#         Redis Hooks         #
# =========================== #

async def init_redis():
    """Initialize Redis connection pool."""
    global redis_pool
    if settings.RATE_LIMIT_ENABLED:
        try:
            redis_pool = redis.ConnectionPool.from_url(
                settings.RATE_LIMIT_REDIS_URL,
                decode_responses=True,
            )
            logger.info("Redis pool initialized")
        except redis.RedisError as e:
            logger.error(f"Failed to initialize Redis pool: {e}")
            redis_pool = None


async def close_redis():
    """Close Redis connection pool."""
    global redis_pool
    if redis_pool:
        await redis_pool.disconnect()
        logger.info("Redis pool closed")
        redis_pool = None


# =========================== #
#         Event Hooks         #
# =========================== #

async def startup():
    """
    Logic to run during FastAPI application startup.
    Useful for initializing resources like DB connections, schedulers, etc.
    """
    logger.info("Starting up application...")

    # Test DB connection (optional, ensures DB is reachable)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(lambda conn: None)  # no-op to check connectivity
        logger.info("Database connection established")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        raise e

    # Initialize Redis
    await init_redis()


async def shutdown():
    """
    Logic to run during FastAPI application shutdown.
    Useful for cleaning up resources or gracefully closing connections.
    """
    logger.info("Shutting down application...")

    # Close Redis
    await close_redis()

    # Dispose DB engine gracefully
    await engine.dispose()
    logger.info("Database engine disposed")


# =========================== #
#      Register to FastAPI    #
# =========================== #

def register_events(app: FastAPI):
    """
    Registers startup and shutdown event handlers to the FastAPI app.
    """
    app.add_event_handler("startup", startup)
    app.add_event_handler("shutdown", shutdown)
