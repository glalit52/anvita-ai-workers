"""Run event stream on Redis Streams, so browsers can reconnect and replay from their last event id.

Falls back to an in-process buffer when Redis is unavailable (single-node development only).
"""

import asyncio
import json
import logging
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any

import redis.asyncio as aioredis

from .config import get_settings

log = logging.getLogger("anvita.events")
MAXLEN = 5000
TTL_SECONDS = 24 * 3600

_redis: aioredis.Redis | None = None
_local: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
_local_cond: dict[str, asyncio.Condition] = defaultdict(asyncio.Condition)


def _client() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(get_settings().redis_url, decode_responses=True, socket_connect_timeout=0.5)
    return _redis


def _key(run_id: str) -> str:
    return f"run:{run_id}:events"


async def publish(run_id: str, event: dict[str, Any]) -> None:
    data = json.dumps(event, default=str)
    try:
        r = _client()
        await r.xadd(_key(run_id), {"d": data}, maxlen=MAXLEN, approximate=True)
        await r.expire(_key(run_id), TTL_SECONDS)
        return
    except Exception:  # noqa: BLE001
        log.warning("redis unavailable; buffering run events in process")
    buf = _local[run_id]
    buf.append((f"{len(buf) + 1}-0", event))
    async with _local_cond[run_id]:
        _local_cond[run_id].notify_all()


async def subscribe(run_id: str, last_id: str = "0", *, block_ms: int = 15000) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    """Yield (event_id, event) from after `last_id`; ends after a terminal event."""
    terminal = {"run.finished", "run.failed", "run.paused", "run.cancelled"}
    try:
        r = _client()
        await r.ping()
        cursor = last_id or "0"
        while True:
            resp = await r.xread({_key(run_id): cursor}, block=block_ms, count=100)
            if not resp:
                yield "", {"type": "ping"}
                continue
            for _stream, entries in resp:
                for eid, fields in entries:
                    cursor = eid
                    ev = json.loads(fields["d"])
                    yield eid, ev
                    if ev.get("type") in terminal:
                        return
    except (aioredis.ConnectionError, OSError, TimeoutError):
        idx = int(last_id.split("-")[0]) if last_id and last_id != "0" else 0
        while True:
            buf = _local[run_id]
            while idx < len(buf):
                eid, ev = buf[idx]
                idx += 1
                yield eid, ev
                if ev.get("type") in terminal:
                    return
            async with _local_cond[run_id]:
                try:
                    await asyncio.wait_for(_local_cond[run_id].wait(), timeout=block_ms / 1000)
                except TimeoutError:
                    yield "", {"type": "ping"}
