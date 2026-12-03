"""Production. Refuses to start with insecure or development-only configuration.

Deployment is planned for slice 7; these guardrails exist from day one so that dev-only
behaviour can't leak into a real deployment.
"""

from django.core.exceptions import ImproperlyConfigured

from everybranch.core.bucket import bucket_options

from .base import *  # noqa: F403
from .base import INSTALLED_APPS, MIDDLEWARE, STATIC_ROOT, env, env_bool

EVERYBRANCH_ENV = "production"
DEMO_NOTICE = False
DEBUG = False

SECRET_KEY = env("SECRET_KEY")
if not SECRET_KEY or SECRET_KEY.startswith(("dev-", "test-")) or len(SECRET_KEY) < 40:
    raise ImproperlyConfigured("Production requires a strong, unique SECRET_KEY (40+ chars).")

if "everybranch.devtools" in INSTALLED_APPS:
    raise ImproperlyConfigured("Development tools must never be installed in production.")

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# How many proxies sit in front of the app (Vercel: 1). Rate limits and login lockouts use
# the visitor's address from X-Forwarded-For, not the proxy's. 0 = use REMOTE_ADDR.
TRUSTED_PROXY_COUNT = int(env("TRUSTED_PROXY_COUNT", "1"))
AXES_IPWARE_PROXY_COUNT = TRUSTED_PROXY_COUNT
AXES_IPWARE_META_PRECEDENCE_ORDER = ["HTTP_X_FORWARDED_FOR", "REMOTE_ADDR"]
SECURE_HSTS_SECONDS = int(env("SECURE_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# Preloading is hard to undo (browsers hard-code the domain as HTTPS-only), so it's opt-in.
SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)
if not SECURE_HSTS_PRELOAD:
    SILENCED_SYSTEM_CHECKS = ["security.W021"]

# Real email delivery. The database email backend stores reset links in plain text and is
# for development/test only.
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env("EMAIL_HOST")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)

CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("CSRF_TRUSTED_ORIGINS").split(",") if o.strip()]

# Static files: served by WhiteNoise (works on Vercel and container hosts alike).
MIDDLEWARE = [MIDDLEWARE[0], "whitenoise.middleware.WhiteNoiseMiddleware", *MIDDLEWARE[1:]]

# Files: private S3-compatible bucket (Cloudflare R2, AWS S3, Backblaze B2...) when configured.
# Every file is still served through EveryBranch's permission checks, never directly.
if bucket_options():
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": bucket_options()},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }

# Vercel's Python builder ignores the project's Build Command, so `collectstatic` may never
# have run there. Without its manifest, every {% static %} lookup would fail and every page
# would be a server error. In that case serve files straight from the apps' static folders
# under their plain names (no content hashes). Docker images run collectstatic, so they keep
# hashed, long-cached file names.
if not (STATIC_ROOT / "staticfiles.json").exists():
    WHITENOISE_USE_FINDERS = True
    STORAGES["staticfiles"] = {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"}

# Shared cache so login lockouts and request limits work across serverless instances.
if env("REDIS_URL"):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": env("REDIS_URL"),
        }
    }
else:
    # Rate limits (password reset, access requests, invitation renewals) then count per
    # server instance only. Shown in the deployment logs.
    import logging

    logging.getLogger("everybranch").warning(
        "REDIS_URL is not set: rate limits are per instance. Set it in production."
    )
