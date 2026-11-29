"""Account use-cases. Every change is audited; UI code calls these instead of saving models."""

from django.db import transaction

from everybranch.audit.models import Category
from everybranch.audit.services import record

from .models import User, UserRole


@transaction.atomic
def create_user(
    *,
    email: str,
    display_name: str,
    password: str | None = None,
    roles=(),
    actor: User | None = None,
    reason: str = "",
    is_dev_seed: bool = False,
) -> User:
    user = User.objects.create_user(
        email=email, password=password, display_name=display_name, is_dev_seed=is_dev_seed
    )
    record(
        actor=actor,
        category=Category.ACCOUNT,
        action="account.created",
        entity=user,
        summary=f"Created an account for {user.display_name}",
        after={"email": user.email, "status": user.status},
        reason=reason,
    )
    for role in roles:
        grant_role(user, role, actor=actor, reason=reason)
    return user


@transaction.atomic
def grant_role(user: User, role: str, *, actor: User | None, reason: str = "") -> bool:
    _, created = UserRole.objects.get_or_create(
        user=user, role=role, defaults={"granted_by": actor}
    )
    if created:
        record(
            actor=actor,
            category=Category.ACCOUNT,
            action="account.role_granted",
            entity=user,
            summary=f"Gave {user.display_name} the {UserRole(role=role).get_role_display()} role",
            after={"role": role},
            reason=reason,
        )
    user.refresh_roles()
    return created


@transaction.atomic
def revoke_role(user: User, role: str, *, actor: User | None, reason: str = "") -> bool:
    deleted, _ = UserRole.objects.filter(user=user, role=role).delete()
    if deleted:
        record(
            actor=actor,
            category=Category.ACCOUNT,
            action="account.role_revoked",
            entity=user,
            summary=f"Removed the {UserRole(role=role).get_role_display()} role from "
            f"{user.display_name}",
            before={"role": role},
            reason=reason,
        )
    user.refresh_roles()
    return bool(deleted)


@transaction.atomic
def set_status(user: User, status: str, *, actor: User | None, reason: str = "") -> None:
    previous = user.status
    if previous == status:
        return
    user.status = status
    user.save(update_fields=["status"])
    record(
        actor=actor,
        category=Category.ACCOUNT,
        action="account.status_changed",
        entity=user,
        summary=f"Changed {user.display_name}'s account from {previous} to {status}",
        before={"status": previous},
        after={"status": status},
        reason=reason,
    )
