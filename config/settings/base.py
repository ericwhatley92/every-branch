"""Settings shared by every environment.

Each environment module (development, test, production) imports * from here and overrides.
The environment is identified by EVERYBRANCH_ENV, which is fixed by the settings module itself,
never by an environment variable, so a stray variable can't switch on dev-only behaviour.
"""

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


EVERYBRANCH_ENV = "base"
DEMO_NOTICE = False  # Shows "all people are fictional" banner in demo environments.

SECRET_KEY = env("SECRET_KEY")
DEBUG = False


def host_names(value: str) -> list[str]:
    """Bare host names from a comma-separated list, forgiving pasted URLs.

    "https://every-branch.vercel.app/" becomes "every-branch.vercel.app"; Django compares the
    request's Host header against bare names only, so a pasted URL would refuse every request.
    """
    hosts = []
    for item in value.split(","):
        item = item.strip()
        for prefix in ("https://", "http://"):
            if item.lower().startswith(prefix):
                item = item[len(prefix) :]
        item = item.split("/", 1)[0].strip()
        if item:
            hosts.append(item)
    return hosts


ALLOWED_HOSTS = host_names(env("ALLOWED_HOSTS", "localhost,127.0.0.1"))
SITE_URL = env("SITE_URL", "http://localhost:8000")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "axes",
    "everybranch.core",
    "everybranch.accounts",
    "everybranch.audit",
    "everybranch.outbox",
    "everybranch.genealogy",
    "everybranch.evidence",
    "everybranch.contributions",
    "everybranch.scrapbook",
    "everybranch.membership",
    "everybranch.publishing",
    "everybranch.printing",
    "everybranch.home",
    "everybranch.handbook",
    "everybranch.errors",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "everybranch.core.middleware.SecurityHeadersMiddleware",
    "everybranch.core.middleware.SamePageUpdateMiddleware",
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "everybranch.core.context_processors.site",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
        "NAME": env("POSTGRES_DB", "everybranch"),
        "USER": env("POSTGRES_USER", "everybranch"),
        "PASSWORD": env("POSTGRES_PASSWORD", ""),
        "CONN_MAX_AGE": 60,
    }
}
if env("DATABASE_URL"):
    # Hosted Postgres (Neon, Vercel Postgres, Fly) provides a single connection URL.
    from urllib.parse import parse_qs, unquote, urlparse

    _url = urlparse(env("DATABASE_URL"))
    DATABASES["default"].update(
        {
            "HOST": _url.hostname or "",
            "PORT": str(_url.port or 5432),
            "NAME": _url.path.lstrip("/"),
            "USER": unquote(_url.username or ""),
            "PASSWORD": unquote(_url.password or ""),
            "OPTIONS": {k: v[0] for k, v in parse_qs(_url.query).items()},
            "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "0")),  # serverless: don't hold connections
            # Neon's pooled host ("-pooler") runs PgBouncer in transaction mode, which can't
            # keep the server-side cursors Django uses for .iterator() (archive exports).
            "DISABLE_SERVER_SIDE_CURSORS": "-pooler." in (_url.hostname or ""),
        }
    )
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Identity -------------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",  # must be first: blocks locked-out attempts
    "everybranch.accounts.backends.EmailBackend",
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
# Where security problems are reported (/.well-known/security.txt).
SECURITY_CONTACT = env("SECURITY_CONTACT", "hello@everybranch.com")
LOGIN_URL = "accounts:sign_in"
LOGIN_REDIRECT_URL = "home:dashboard"
LOGOUT_REDIRECT_URL = "home:index"
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24  # 24 hours

SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # two weeks
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True

# Login throttling (django-axes): lock a username+IP pair after repeated failures.
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "accounts/locked_out.html"
AXES_USERNAME_CALLABLE = "everybranch.accounts.backends.lockout_username"

# --- Security headers -----------------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# --- Email ----------------------------------------------------------------------------------
EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "EveryBranch <no-reply@everybranch.test>")

# --- Static & media -------------------------------------------------------------------------
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "var" / "static"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "var" / "media")))
# No MEDIA_URL route exists: every file goes through an authorizing view (scrapbook.views.file).
MAX_UPLOAD_BYTES = int(env("MAX_UPLOAD_MB", "25")) * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# --- Locale ---------------------------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = env("TIME_ZONE", "America/New_York")
USE_I18N = True
USE_TZ = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
