from __future__ import annotations

import time
import uuid
from collections import deque

from app.core.errors import RateLimitError
from app.events.bus import get_redis_client

# Atomic rolling-window rate limiter using a Redis sorted set.
_LUA_SLIDING_WINDOW = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
local count = redis.call('ZCARD', key)
if count >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry = window
    if #oldest >= 2 then
        retry = math.max(1, math.ceil((tonumber(oldest[2]) + window) - now))
    end
    return {0, retry}
end
redis.call('ZADD', key, now, member)
redis.call('EXPIRE', key, math.ceil(window) + 1)
return {1, 0}
"""

_memory_windows: dict[str, deque[float]] = {}


def reset_memory_rate_limits() -> None:
    _memory_windows.clear()


async def check_rate_limit(
    *,
    scope: str,
    subject_id: str,
    max_requests: int,
    window_seconds: int,
) -> None:
    """Enforce rolling-window rate limit using Redis (or in-memory fallback locally)."""
    key = f"krikbuzz:rl:{scope}:{subject_id}"
    now = time.time()
    client = await get_redis_client()

    if client is not None:
        try:
            res = await client.eval(
                _LUA_SLIDING_WINDOW,
                1,
                key,
                str(now),
                str(window_seconds),
                str(max_requests),
                f"{now}:{uuid.uuid4().hex[:8]}",
            )
            allowed = int(res[0]) == 1
            retry_after = int(res[1])
            if not allowed:
                raise RateLimitError(
                    detail=f"Rate limit exceeded: max {max_requests} requests per {window_seconds}s.",
                    retry_after=max(1, retry_after),
                )
            return
        except RateLimitError:
            raise
        except Exception:
            pass

    # In-memory fallback for single-instance local dev/tests when Redis is absent
    dq = _memory_windows.setdefault(key, deque())
    cutoff = now - window_seconds
    while dq and dq[0] <= cutoff:
        dq.popleft()
    if len(dq) >= max_requests:
        retry_after = max(1, int((dq[0] + window_seconds) - now) + 1)
        raise RateLimitError(
            detail=f"Rate limit exceeded: max {max_requests} requests per {window_seconds}s.",
            retry_after=retry_after,
        )
    dq.append(now)
