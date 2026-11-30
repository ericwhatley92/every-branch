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


def safe_next(request, fallback: str) -> str:
    """A ``next`` target only if it stays on this site; otherwise the fallback."""
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return fallback
