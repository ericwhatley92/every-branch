"""Who may read which parts of the audit history."""

from .capabilities import Cap, capabilities_for


def audit_categories_visible_to(user) -> frozenset[str]:
    from everybranch.audit.models import Category

    caps = capabilities_for(user)
    if Cap.VIEW_FULL_AUDIT in caps:
        return frozenset(Category.values)
    if Cap.VIEW_GENEALOGY_AUDIT in caps:
        return frozenset({Category.GENEALOGY})
    return frozenset()
