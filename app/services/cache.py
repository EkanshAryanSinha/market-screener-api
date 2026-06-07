"""
Redis caching layer.

All market data fetches go through here so we avoid hammering yfinance
on every request. Cache keys are namespaced by data type + ticker.
"""

import json
import logging
from typing import Any

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)

_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis:
        await _redis.aclose()
        _redis = None


async def get_cached(key: str) -> Any | None:
    """Return cached value or None if missing/expired."""
    r = await get_redis()
    raw = await r.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Cache decode error for key %s", key)
        return None


async def set_cached(key: str, value: Any, ttl: int) -> None:
    """Serialize value and store with TTL (seconds)."""
    r = await get_redis()
    await r.setex(key, ttl, json.dumps(value, default=str))


async def invalidate(key: str) -> None:
    r = await get_redis()
    await r.delete(key)


# ── Namespaced key helpers ────────────────────────────────────────────────────

def price_key(ticker: str, period: str) -> str:
    return f"price:{ticker.upper()}:{period}"


def indicators_key(ticker: str, period: str) -> str:
    return f"indicators:{ticker.upper()}:{period}"


def screen_key(filters_hash: str) -> str:
    return f"screen:{filters_hash}"
