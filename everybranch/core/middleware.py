from django.conf import settings
from django.http import HttpResponse

CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)


SWAP_HEADER = "HTTP_X_EVERYBRANCH_SWAP"


class SamePageUpdateMiddleware:
    """Support for same-page updates (ADR-0006, static/js/page-swap.js).

    A background request can't see a redirect before the browser follows it, and following it
    in the background would use up the one-time "Saved." messages. So for those requests a
    redirect is reported instead: 204 with ``X-EveryBranch-Location``. The script then either
    updates the current page in place or navigates there normally.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.META.get(SWAP_HEADER) == "1" and response.status_code in (301, 302, 303, 307):
            location = response.headers.get("Location", "")
            reported = HttpResponse(status=204)
            reported.headers["X-EveryBranch-Location"] = location
            reported.cookies = response.cookies  # e.g. a new session after signing in
            return reported
        return response


class SecurityHeadersMiddleware:
    """Content Security Policy, permissions policy, and privacy-aware caching.

    Any response to a signed-in user may contain private family information, so it is marked
    ``private, no-store``: browsers and shared caches must not keep it (SPEC §30, §45).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # Django's debug error page relies on inline styles; leave it readable in development.
        if not (settings.DEBUG and response.status_code >= 500):
            response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()"
        )
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            response.headers["Cache-Control"] = "private, no-store"
        return response
