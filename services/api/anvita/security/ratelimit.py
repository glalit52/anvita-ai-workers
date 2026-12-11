"""Fixed-window rate limiting on Redis, with an in-process fallback so the API still runs without Redis."""

import time
from collections import defaultdict

import redis.asyncio as aioredis

from ..config import get_settings

_redis: aioredis.Redis | None = None
_local: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))


def _client() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(get_settings().redis_url, socket_timeout=0.25, socket_connect_timeout=0.25)
    return _redis


async def hit(key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
    """Count one request. Returns (allowed, remaining)."""
    bucket = int(time.time() // window_seconds)
    rkey = f"rl:{key}:{bucket}"
    try:
        pipe = _client().pipeline()
        pipe.incr(rkey)
        pipe.expire(rkey, window_seconds + 1)
        count, _ = await pipe.execute()
    except Exception:  # noqa: BLE001 — Redis down: degrade to per-process limits rather than failing open
        b, c = _local[key]
        count = c + 1 if b == bucket else 1
        _local[key] = (bucket, count)
    return count <= limit, max(0, limit - count)
