"""Record unexpected errors without capturing private information.

``record`` never raises: if the database itself is the problem, the error still reaches the
server log (with its reference code) and the visitor still gets the error page.
"""

import hashlib
import logging
import re
import secrets
import sys
import traceback
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

log = logging.getLogger("everybranch.errors")

KEEP_FOR = timedelta(days=90)
MAX_MESSAGE = 1000
MAX_FRAMES = 40
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
OWN_CODE = ("everybranch/", "config/")


def new_code() -> str:
    raw = secrets.token_hex(4).upper()
    return f"{raw[:4]}-{raw[4:]}"


def scrub(message: str) -> str:
    """Error messages can quote data (a duplicate email, a name); blank out email addresses
    and keep them short."""
    # Shorten first: the pattern is then always run on a bounded string.
    return EMAIL.sub("[email]", (message or "")[: MAX_MESSAGE * 2])[:MAX_MESSAGE]


# Paths that carry a secret (invitation links, password-reset links): the secret part is
# replaced before the path is stored, so the error log never holds a working link.
SECRET_PATHS = [
    (re.compile(r"^(/join/)[^/]+"), r"\1[token]"),
    (re.compile(r"^(/password-reset/)[^/]+/[^/]+"), r"\1[uid]/[token]"),
]


def safe_path(path: str) -> str:
    for pattern, replacement in SECRET_PATHS:
        path = pattern.sub(replacement, path)
    return path[:500]


def _short(filename: str) -> str:
    path = Path(filename)
    try:
        return str(path.relative_to(settings.BASE_DIR))
    except ValueError:
        parts = path.parts
        if "site-packages" in parts:
            return "/".join(parts[parts.index("site-packages") + 1 :])
        return path.name


def frames_of(exc: BaseException) -> list[dict]:
    """Where the error happened: file, line, function and that line of code. Never the
    values of variables, which could hold anything from a password to a family record."""
    summary = traceback.extract_tb(exc.__traceback__)[-MAX_FRAMES:]
    return [
        {
            "file": _short(f.filename),
            "line": f.lineno,
            "function": f.name,
            "code": scrub(f.line or "")[:300],
        }
        for f in summary
    ]


def fingerprint(error_type: str, frames: list[dict]) -> str:
    own = [f for f in frames if f["file"].startswith(OWN_CODE)]
    where = (own or frames or [{"file": "", "function": ""}])[-1]
    key = f"{error_type}|{where['file']}|{where['function']}"
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def record(exc: BaseException, *, source: str = "web", request=None, context=None) -> str:
    """Store one report; return its reference code (even if storing failed)."""
    code = new_code()
    try:
        from .models import ErrorReport

        error_type = f"{type(exc).__module__}.{type(exc).__qualname__}".removeprefix("builtins.")
        frames = frames_of(exc)
        fields = {
            "code": code,
            "source": source,
            "error_type": error_type[:200],
            "message": scrub(str(exc)),
            "frames": frames,
            "fingerprint": fingerprint(error_type, frames),
            "context": context or {},
        }
        if request is not None:
            user = getattr(request, "user", None)
            match = getattr(request, "resolver_match", None)
            fields.update(
                method=request.method[:10],
                path=safe_path(request.path),
                view=(match.view_name if match else "")[:200],
                user_id=str(user.pk) if user is not None and user.is_authenticated else "",
            )
        ErrorReport.objects.create(**fields)
        ErrorReport.objects.filter(occurred_at__lt=timezone.now() - KEEP_FOR).delete()
    except Exception:  # noqa: BLE001 — reporting must never cause a second failure
        log.exception("Couldn't store error report %s", code)
    log.error("Error %s (%s)", code, type(exc).__name__)
    return code


def on_request_exception(sender, request=None, **kwargs):
    exc = sys.exc_info()[1]
    if exc is None or request is None:
        return
    request.error_code = record(exc, source="web", request=request)
