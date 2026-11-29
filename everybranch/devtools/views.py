from django.contrib import messages
from django.contrib.auth import login, logout
from django.core.management import call_command
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from everybranch.accounts.models import User
from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.outbox.models import OutboundEmail
from everybranch.policy import capabilities_for
from seed.datasets import DATASETS, DEV_PASSWORD


def index(request):
    accounts = User.objects.filter(is_dev_seed=True).prefetch_related("roles").order_by("email")
    return render(
        request,
        "devtools/index.html",
        {
            "accounts": accounts,
            "dev_password": DEV_PASSWORD,
            "datasets": sorted(DATASETS),
            "current_caps": sorted(capabilities_for(request.user)),
        },
    )


PRIVATE_PREFIXES = ("/family/", "/editorial/")


def _safe_next(request, fallback: str) -> str:
    """Stay on a private page after switching (to compare views); otherwise go to the dashboard,
    so it's obvious the switch happened."""
    target = request.POST.get("next") or ""
    if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}) and (
        target.startswith(PRIVATE_PREFIXES)
    ):
        return target
    return fallback


@require_POST
def switch_user(request):
    """Shortcut sign-in as a seeded account. Real sign-in is still tested end to end."""
    target = request.POST.get("user", "")
    if target == "anonymous":
        logout(request)
        return redirect("home:index")
    user = get_object_or_404(User, pk=target, is_dev_seed=True, status=User.Status.ACTIVE)
    login(request, user, backend="everybranch.accounts.backends.EmailBackend")
    record(
        actor=user,
        category=Category.SYSTEM,
        action="dev.switched_user",
        entity=user,
        summary=f"Development toolbar signed in as {user.display_name}",
    )
    return redirect(_safe_next(request, "home:dashboard"))


def inbox(request):
    return render(request, "devtools/inbox.html", {"emails": OutboundEmail.objects.all()[:200]})


def inbox_detail(request, pk):
    email = get_object_or_404(OutboundEmail, pk=pk)
    return render(request, "devtools/inbox_detail.html", {"email": email})


@require_POST
def reset(request):
    if request.POST.get("confirm") != "RESET":
        messages.error(request, "Type RESET in capitals to confirm. Nothing was changed.")
        return redirect("devtools:index")
    dataset = request.POST.get("dataset", "minimal")
    if dataset not in DATASETS:
        messages.error(request, "Unknown dataset.")
        return redirect("devtools:index")
    call_command("seed", dataset=dataset, reset=True, yes=True, verbosity=0)
    logout(request)
    messages.success(request, f"All data was erased and the “{dataset}” dataset was loaded.")
    return redirect("devtools:index")
