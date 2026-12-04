from __future__ import annotations

import asyncio
import hashlib
import os
from uuid import uuid4

import redis.asyncio as redis_asyncio
from fastapi import HTTPException
from redis.exceptions import RedisError

ANONYMOUS_CSV_RATE_LIMIT = 5
ANONYMOUS_CSV_RATE_WINDOW_MS = 60_000
_REDIS_CLIENT: redis_asyncio.Redis | None = None

# One atomic Redis script makes the rolling-window decision and write indivisible
# across concurrent API workers and instances. Redis TIME avoids app-clock skew.
_RATE_LIMIT_LUA = """
local t = redis.call('TIME')
local now_ms = (tonumber(t[1]) * 1000) + math.floor(tonumber(t[2]) / 1000)
local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])

redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now_ms - window_ms)
local count = redis.call('ZCARD', KEYS[1])

if count >= limit then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    local retry_after = math.max(1, math.ceil((tonumber(oldest[2]) + window_ms - now_ms) / 1000))
    return {0, retry_after}
end

redis.call('ZADD', KEYS[1], now_ms, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window_ms)
return {1, 0}
"""


def _get_redis_client() -> redis_asyncio.Redis:
    global _REDIS_CLIENT
    redis_url = os.getenv("REDIS_URL", "").strip()
    if not redis_url:
        raise HTTPException(
            status_code=503,
            detail="Anonymous CSV analysis is temporarily unavailable because rate limiting is not configured.",
        )
    if _REDIS_CLIENT is None:
        _REDIS_CLIENT = redis_asyncio.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
            health_check_interval=30,
        )
    return _REDIS_CLIENT


async def enforce_anonymous_csv_rate_limit(client_ip: str) -> None:
    """Enforce five anonymous CSV analyses per IP in a shared Redis rolling window."""
    # Hash the address so raw client IPs are not stored in Redis keys.
    ip_digest = hashlib.sha256((client_ip or "unknown").encode("utf-8")).hexdigest()
    key = f"bizpilot:rate-limit:anonymous-csv:v1:{ip_digest}"
    try:
        result = await _get_redis_client().eval(
            _RATE_LIMIT_LUA,
            1,
            key,
            ANONYMOUS_CSV_RATE_WINDOW_MS,
            ANONYMOUS_CSV_RATE_LIMIT,
            uuid4().hex,
        )
    except (RedisError, OSError, asyncio.TimeoutError) as exc:
        # Fail closed: never silently fall back to per-process counters.
        raise HTTPException(
            status_code=503,
            detail="Anonymous CSV analysis is temporarily unavailable because the rate-limiting service is unavailable.",
            headers={"Retry-After": "5"},
        ) from exc

    allowed, retry_after = int(result[0]), max(1, int(result[1]))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many anonymous CSV analyses. Please try again shortly.",
            headers={"Retry-After": str(retry_after)},
        )


async def close_redis_client() -> None:
    """Close the shared Redis connection pool during graceful application shutdown."""
    global _REDIS_CLIENT
    if _REDIS_CLIENT is not None:
        await _REDIS_CLIENT.aclose()
        _REDIS_CLIENT = None
