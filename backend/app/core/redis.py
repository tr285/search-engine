"""
Async Redis client factory with helpers for caching, rate limiting, and session management.
Provides:
- get_redis_client()  — raw aioredis client
- RedisCache          — typed get/set/delete cache helper
- query_cache         — pre-built cache for search results
- make_cache_key()    — deterministic cache key builder
"""
from __future__ import annotations

import hashlib
import json
import pickle
from typing import Any

import redis.asyncio as aioredis
from redis.asyncio import Redis

from app.core.config import settings
from app.core.logging import logger

_redis_client: Redis | None = None


async def get_redis_client() -> Redis:
    """Return the shared Redis client, creating it if necessary."""
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=False,
            max_connections=settings.REDIS_MAX_CONNECTIONS,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
        )
    return _redis_client


async def check_redis_connection() -> bool:
    """Ping Redis and return True if healthy."""
    try:
        client = await get_redis_client()
        return await client.ping()
    except Exception as exc:
        logger.warning(f"Redis health check failed: {exc}")
        return False


async def close_redis() -> None:
    """Close the shared Redis connection."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
        logger.info("Redis connection closed.")


# ---------------------------------------------------------------------------
# Cache key builder
# ---------------------------------------------------------------------------
def make_cache_key(*parts: Any) -> str:
    """Build a deterministic, safe cache key from arbitrary parts."""
    raw = ":".join(str(p) for p in parts if p is not None)
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


# ---------------------------------------------------------------------------
# Generic typed cache helper
# ---------------------------------------------------------------------------
class RedisCache:
    """
    Typed Redis cache wrapper with JSON serialisation.
    Falls back gracefully if Redis is unavailable.
    """

    def __init__(
        self,
        namespace: str = "cache",
        default_ttl: int = 300,
    ) -> None:
        self.namespace = namespace
        self.default_ttl = default_ttl

    def _key(self, key: str) -> str:
        return f"{self.namespace}:{key}"

    async def get(self, key: str) -> Any | None:
        try:
            client = await get_redis_client()
            raw = await client.get(self._key(key))
            if raw is None:
                return None
            return json.loads(raw)
        except Exception as exc:
            logger.debug(f"Cache get failed [{self.namespace}:{key}]: {exc}")
            return None

    async def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        try:
            client = await get_redis_client()
            serialized = json.dumps(value, default=str)
            await client.setex(self._key(key), ttl or self.default_ttl, serialized)
            return True
        except Exception as exc:
            logger.debug(f"Cache set failed [{self.namespace}:{key}]: {exc}")
            return False

    async def delete(self, key: str) -> bool:
        try:
            client = await get_redis_client()
            result = await client.delete(self._key(key))
            return bool(result)
        except Exception as exc:
            logger.debug(f"Cache delete failed [{self.namespace}:{key}]: {exc}")
            return False

    async def exists(self, key: str) -> bool:
        try:
            client = await get_redis_client()
            return bool(await client.exists(self._key(key)))
        except Exception:
            return False

    async def flush_namespace(self) -> int:
        """Delete all keys in this namespace."""
        try:
            client = await get_redis_client()
            keys = await client.keys(f"{self.namespace}:*")
            if keys:
                return await client.delete(*keys)
            return 0
        except Exception:
            return 0


# ---------------------------------------------------------------------------
# Pre-built caches
# ---------------------------------------------------------------------------
query_cache = RedisCache(namespace="se:query", default_ttl=120)
page_cache = RedisCache(namespace="se:page", default_ttl=3600)
user_cache = RedisCache(namespace="se:user", default_ttl=300)
autocomplete_cache = RedisCache(namespace="se:ac", default_ttl=60)


# ---------------------------------------------------------------------------
# Rate limiter helper
# ---------------------------------------------------------------------------
async def is_rate_limited(key: str, max_requests: int, window_seconds: int) -> bool:
    """Check if a key has exceeded rate limits using a simple counter."""
    try:
        client = await get_redis_client()
        current = await client.incr(key)
        if current == 1:
            await client.expire(key, window_seconds)
        return current > max_requests
    except Exception:
        return False  # Fail open


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------
async def set_session(session_id: str, data: dict, ttl: int = 86400) -> None:
    """Store a session in Redis."""
    try:
        client = await get_redis_client()
        await client.setex(f"session:{session_id}", ttl, json.dumps(data))
    except Exception as exc:
        logger.warning(f"Failed to set session: {exc}")


async def get_session(session_id: str) -> dict | None:
    """Retrieve a session from Redis."""
    try:
        client = await get_redis_client()
        raw = await client.get(f"session:{session_id}")
        return json.loads(raw) if raw else None
    except Exception:
        return None


async def delete_session(session_id: str) -> None:
    """Delete a session from Redis."""
    try:
        client = await get_redis_client()
        await client.delete(f"session:{session_id}")
    except Exception as exc:
        logger.warning(f"Failed to delete session: {exc}")
