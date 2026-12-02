from django.contrib import messages
from django.http import HttpResponseServerError
from django.shortcuts import get_object_or_404, redirect, render
from django.template import loader
from django.utils import timezone
from django.views.decorators.http import require_POST

from everybranch.policy import Cap, require_cap

from .models import ErrorReport

RECENT = 2000  # reports considered when grouping; older ones still open by code


def server_error(request):
    """The 500 page, with the reference code the person can quote. Rendered without context
    processors, so it still works when the database is the thing that failed."""
    code = getattr(request, "error_code", "")
    return HttpResponseServerError(loader.get_template("500.html").render({"code": code}))


def _groups(show: str):
    groups: dict[str, dict] = {}
    for report in ErrorReport.objects.all()[:RECENT]:
        group = groups.get(report.fingerprint)
        if group is None:
            groups[report.fingerprint] = {"latest": report, "count": 1}
        else:
            group["count"] += 1
    rows = list(groups.values())
    for row in rows:
        row["open"] = row["latest"].resolved_at is None
    if show != "all":
        rows = [row for row in rows if row["open"]]
    return rows


def _normal_code(code: str) -> str:
    code = code.strip().upper()
    if len(code) == 8 and "-" not in code:
        code = f"{code[:4]}-{code[4:]}"
    return code


@require_cap(Cap.VIEW_FULL_AUDIT)
def error_log(request):
    code = _normal_code(request.GET.get("code", ""))
    if code:
        report = ErrorReport.objects.filter(code=code).first()
        if report:
            return redirect("errors:detail", code=report.code)
        messages.error(request, f"No error with the code {code}. Codes are kept for 90 days.")
    show = "all" if request.GET.get("show") == "all" else "open"
    return render(request, "errors/log.html", {"groups": _groups(show), "show": show, "code": code})


@require_cap(Cap.VIEW_FULL_AUDIT)
def error_detail(request, code):
    report = get_object_or_404(ErrorReport, code=_normal_code(code))
    same = ErrorReport.objects.filter(fingerprint=report.fingerprint)
    return render(
        request,
        "errors/detail.html",
        {"report": report, "count": same.count(), "recent": same.exclude(pk=report.pk)[:10]},
    )


@require_POST
@require_cap(Cap.VIEW_FULL_AUDIT)
def resolve(request, code):
    report = get_object_or_404(ErrorReport, code=_normal_code(code))
    ErrorReport.objects.filter(fingerprint=report.fingerprint, resolved_at__isnull=True).update(
        resolved_at=timezone.now()
    )
    messages.success(request, "Marked as fixed. If it happens again, it will reappear here.")
    return redirect("errors:log")
