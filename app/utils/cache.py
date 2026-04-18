"""
In-memory TTL caching layer.
Uses cachetools.TTLCache. Thread-safe via RLock.
"""

import time
from threading import RLock
from typing import Any, Callable, Optional
from cachetools import TTLCache

from app.config.settings import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

_lock = RLock()

# Shared caches with TTL
_insights_cache: TTLCache = TTLCache(maxsize=10, ttl=settings.cache_ttl_seconds)
_summary_cache: TTLCache = TTLCache(maxsize=10, ttl=settings.cache_ttl_seconds)
_trends_cache: TTLCache = TTLCache(maxsize=50, ttl=settings.cache_ttl_seconds)


def get_cached(cache: TTLCache, key: str) -> Optional[Any]:
    with _lock:
        value = cache.get(key)
        if value is not None:
            logger.info(f"Cache HIT for key: {key}")
        return value


def set_cached(cache: TTLCache, key: str, value: Any) -> None:
    with _lock:
        cache[key] = value
        logger.info(f"Cache SET for key: {key} (TTL={settings.cache_ttl_seconds}s)")


def invalidate_all() -> None:
    """Clear all caches — called after a new ingestion run."""
    with _lock:
        _insights_cache.clear()
        _summary_cache.clear()
        _trends_cache.clear()
    logger.info("All caches invalidated")


# Convenience accessors
insights_cache = _insights_cache
summary_cache = _summary_cache
trends_cache = _trends_cache
