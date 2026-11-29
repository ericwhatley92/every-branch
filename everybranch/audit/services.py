import re
from typing import Any

from .models import AuditEvent

SYSTEM_ACTOR_LABEL = "EveryBranch (system)"
REDACTED = "[redacted]"
_SENSITIVE_KEY = re.compile(r"(password|passwd|token|secret|hash|otp|api_?key)", re.IGNORECASE)


def scrub(value: Any) -> Any:
    """Remove secret-looking values from audit payloads, recursively."""
    if isinstance(value, dict):
        return {
            key: REDACTED if _SENSITIVE_KEY.search(str(key)) else scrub(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple):
        return [scrub(item) for item in value]
    return value


def record(
    *,
    actor,
    category: str,
    action: str,
    summary: str,
    entity=None,
    entity_type: str = "",
    entity_id: str = "",
    entity_label: str = "",
    before: Any = None,
    after: Any = None,
    reason: str = "",
    context: dict | None = None,
) -> AuditEvent:
    """Write an audit event. ``actor`` may be None for system actions (seed, commands)."""
    actor_obj = actor if actor is not None and getattr(actor, "is_authenticated", False) else None
    if entity is not None:
        entity_type = entity_type or entity._meta.label_lower
        entity_id = entity_id or str(entity.pk)
        entity_label = entity_label or str(entity)
    return AuditEvent.objects.create(
        actor=actor_obj,
        actor_label=str(actor_obj) if actor_obj else SYSTEM_ACTOR_LABEL,
        category=category,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_label=entity_label[:255],
        summary=summary,
        before=scrub(before),
        after=scrub(after),
        reason=reason,
        context=scrub(context or {}),
    )
