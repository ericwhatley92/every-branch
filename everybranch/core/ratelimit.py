"""Simple fixed-window rate limits on the shared cache (Redis in production).

Atomic: ``cache.add`` starts a window and ``cache.incr`` counts within it, so two requests at
once can't both slip under the limit. Without Redis (no REDIS_URL), each server instance has
its own memory cache and the limits are only per instance: set REDIS_URL in production.
"""

from django.core.cache import cache


def hit(key: str, limit: int, window_seconds: int) -> bool:
    """Count one attempt; True if this one is over the limit."""
    key = f"ratelimit:{key}"
    if cache.add(key, 1, window_seconds):
        return 1 > limit
    try:
        count = cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, window_seconds)
        count = 1
    return count > limit
