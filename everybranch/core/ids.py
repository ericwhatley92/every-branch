"""Helpers for ids that arrive in query strings and form fields (not URL converters).

A malformed UUID in ``?person=`` would otherwise reach the database as a ValidationError and
become a server error; treat it like any other id that doesn't exist.
"""

import uuid

from django.http import Http404
from django.utils.http import url_has_allowed_host_and_scheme


def is_uuid(value) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (TypeError, ValueError, AttributeError):
        return False


def uuid_or_404(value):
    if not is_uuid(value):
        raise Http404
    return value


def uuids(values) -> list:
    """Only the well-formed ids from a list (e.g. ``getlist("circles")``)."""
    return [v for v in values if is_uuid(v)]


def client_ip(request) -> str:
    """The visitor's address. Behind a proxy (Vercel, a load balancer) REMOTE_ADDR is the
    proxy's, so with TRUSTED_PROXY_COUNT = n we take the n-th address from the right of
    X-Forwarded-For — the one our own proxy saw. Addresses further left can be forged."""
    from django.conf import settings

    count = getattr(settings, "TRUSTED_PROXY_COUNT", 0)
    forwarded = [
        part.strip()
        for part in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")
        if part.strip()
    ]
    if count and len(forwarded) >= count:
        return forwarded[-count]
    return request.META.get("REMOTE_ADDR", "unknown")


def safe_next(request, fallback: str) -> str:
    """A ``next`` target only if it stays on this site; otherwise the fallback."""
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return fallback
