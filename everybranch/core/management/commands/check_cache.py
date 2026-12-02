"""Prove the shared Redis cache (REDIS_URL) works the way sign-in limits need it to."""

import os
import uuid

from django.core.cache.backends.redis import RedisCache
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Connect to REDIS_URL with production's cache backend; set, count, read and delete."

    def handle(self, *args, **options):
        url = os.environ.get("REDIS_URL", "")
        if not url:
            raise CommandError("REDIS_URL isn't set, so there's no shared cache to check.")
        if not url.startswith("rediss://"):
            self.stdout.write(self.style.WARNING("Warning: REDIS_URL isn't rediss:// (not TLS)."))

        cache = RedisCache(url, {})  # the same backend production settings use
        key = f"everybranch-check:{uuid.uuid4().hex}"
        try:
            info = cache._cache.get_client(write=False).info("server")
            self.stdout.write(f"Server:    Redis {info.get('redis_version', '?')}")
            cache.set(key, 1, timeout=60)
            cache.incr(key)  # sign-in lockouts and request limits count like this
            value = cache.get(key)
        except Exception as exc:
            raise CommandError(f"Couldn't use the cache: {exc}") from exc
        finally:
            try:
                cache.delete(key)
            except Exception:  # noqa: S110 (already reporting the real error)
                pass
        if value != 2:
            raise CommandError(f"Counting failed: expected 2, read back {value!r}.")
        self.stdout.write("Set/count/read: passed")
        self.stdout.write(self.style.SUCCESS("Cache check passed (test key deleted)."))
