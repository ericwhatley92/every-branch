from django.conf import settings
from django.contrib.auth.backends import ModelBackend


def lockout_username(request, credentials=None) -> str:
    """The username django-axes counts failures against.

    Our sign-in form posts the email in a field named ``username``, while axes would default to
    the model's USERNAME_FIELD (``email``). Without this, failures and lockout checks read
    different keys and the lockout never triggers. Lower-casing also stops attackers from
    dodging the limit with case variations of the same address.
    """
    value = (credentials or {}).get("username")
    if value is None and request is not None:
        value = request.POST.get("username", "")
    return (value or "").strip().lower()


class EmailBackend(ModelBackend):
    """Email + password sign-in.

    Inactive accounts (suspended, deactivated) can neither sign in nor keep an existing
    session: ``get_user`` applies the same check on every request, so suspension takes effect
    immediately. Demo-seed accounts are refused outright in production.
    """

    def user_can_authenticate(self, user) -> bool:
        if not super().user_can_authenticate(user):
            return False
        if getattr(user, "is_dev_seed", False) and settings.EVERYBRANCH_ENV == "production":
            return False
        return True
