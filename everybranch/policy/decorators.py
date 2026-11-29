from functools import wraps

from django.core.exceptions import PermissionDenied

from .capabilities import Cap, has_any_cap


def redirect_to_login(next_url: str):
    # Imported lazily: auth views import the user model, which imports this package.
    from django.contrib.auth.views import redirect_to_login as _redirect

    return _redirect(next_url)


def require_cap(*caps: Cap):
    """Require the signed-in user to hold at least one of ``caps``.

    Anonymous visitors are sent to sign in; signed-in users without the capability get 403.
    """
    if not caps:
        raise ValueError("require_cap needs at least one capability")

    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not has_any_cap(request.user, caps):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapped

    return decorator


def require_signed_in(view):
    """Any active, signed-in account (e.g. account settings), regardless of role."""

    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        return view(request, *args, **kwargs)

    return wrapped
