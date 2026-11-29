from django.utils.functional import SimpleLazyObject


def _toolbar_data():
    from everybranch.accounts.models import User
    from everybranch.outbox.models import OutboundEmail

    return {
        "accounts": list(
            User.objects.filter(is_dev_seed=True, status=User.Status.ACTIVE)
            .order_by("email")
            .values("id", "email", "display_name")
        ),
        "inbox_count": OutboundEmail.objects.count(),
    }


def dev_toolbar(request):
    return {"dev_toolbar": SimpleLazyObject(_toolbar_data)}
