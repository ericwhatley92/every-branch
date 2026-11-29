from django.core.paginator import Paginator
from django.shortcuts import render

from everybranch.policy import Cap, require_cap
from everybranch.policy.audit import audit_categories_visible_to

from .models import AuditEvent, Category


@require_cap(Cap.VIEW_FULL_AUDIT, Cap.VIEW_GENEALOGY_AUDIT)
def history(request):
    allowed = audit_categories_visible_to(request.user)
    events = AuditEvent.objects.select_related("actor").filter(category__in=allowed)
    selected = request.GET.get("category", "")
    if selected in allowed:
        events = events.filter(category=selected)
    else:
        selected = ""
    page = Paginator(events, 50).get_page(request.GET.get("page"))
    categories = [(value, label) for value, label in Category.choices if value in allowed]
    return render(
        request,
        "audit/history.html",
        {"page": page, "categories": categories, "selected": selected},
    )
