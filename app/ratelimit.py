"""Rate limits, counted in Redis so that all processes share them."""

from redis.asyncio import Redis

from app.config import get_settings
from app.errors import Problem

redis: Redis = Redis.from_url(
    get_settings().redis_url, socket_timeout=2, socket_connect_timeout=2, decode_responses=True
)


async def limit(name: str, who: object, times: int, seconds: int) -> None:
    """Allow `times` calls in each period of `seconds`, and refuse the rest."""
    if not get_settings().rate_limits:
        return
    key = f"limit:{name}:{who}"
    async with redis.pipeline(transaction=True) as pipe:
        pipe.set(key, 0, ex=seconds, nx=True)
        pipe.incr(key)
        pipe.ttl(key)
        _, count, ttl = await pipe.execute()
    if count > times:
        wait = str(max(ttl, 1))
        raise Problem(429, "rate_limited", "Too many requests. Try later.", **{"Retry-After": wait})
