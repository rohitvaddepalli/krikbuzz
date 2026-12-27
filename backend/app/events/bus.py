from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import redis.asyncio as redis_async
from app.core.config import get_settings

logger = logging.getLogger(__name__)

CHANNEL_PREFIX = "krikbuzz:match:"


def match_channel(match_id: str) -> str:
    return f"{CHANNEL_PREFIX}{match_id}"


_redis_client: redis_async.Redis | None = None
_redis_failed = False


async def get_redis_client() -> redis_async.Redis | None:
    """Return a connected Redis client, or None if Redis is unavailable."""
    global _redis_client, _redis_failed
    if _redis_failed:
        return None
    if _redis_client is not None:
        return _redis_client
    settings = get_settings()
    try:
        client = redis_async.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=2.0,
        )
        await client.ping()
        _redis_client = client
        return _redis_client
    except Exception as exc:
        logger.warning("Redis unavailable; falling back to local mode", extra={"error": str(exc)})
        _redis_failed = True
        return None


async def reset_redis_client() -> None:
    global _redis_client, _redis_failed
    if _redis_client is not None:
        try:
            await _redis_client.aclose()
        except Exception:
            pass
    _redis_client = None
    _redis_failed = False


async def publish_match_event(match_id: str, payload: dict[str, Any]) -> bool:
    """Publish an event envelope to Redis Pub/Sub. Returns True if published."""
    client = await get_redis_client()
    if client is None:
        return False
    try:
        await client.publish(match_channel(match_id), json.dumps(payload, default=str))
        return True
    except Exception as exc:
        logger.warning(
            "Redis publish failed",
            extra={"match_id": match_id, "error": str(exc)},
        )
        await reset_redis_client()
        return False


class LocalEventBus:
    """In-process fan-out fallback used when Redis is unavailable."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = {}

    def subscribe(self, match_id: str) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=256)
        self._subscribers.setdefault(match_id, set()).add(q)
        return q

    def unsubscribe(self, match_id: str, q: asyncio.Queue[dict[str, Any]]) -> None:
        subs = self._subscribers.get(match_id)
        if subs:
            subs.discard(q)
            if not subs:
                self._subscribers.pop(match_id, None)

    def publish(self, match_id: str, payload: dict[str, Any]) -> None:
        for q in list(self._subscribers.get(match_id, ())):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass


local_bus = LocalEventBus()
