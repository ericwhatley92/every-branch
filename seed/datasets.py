"""Dataset registry.

Slice 0 provides accounts only. Genealogy, scrapbook and publishing content join the
``minimal`` and ``standard`` datasets as their slices land (docs/CHECKLIST.md).
"""

from collections.abc import Callable
from dataclasses import dataclass

from everybranch.accounts.models import User
from everybranch.accounts.services import create_user, set_status
from everybranch.policy import Role

from .datasets_common import DEV_PASSWORD  # noqa: F401 (re-exported for dev tools and tests)

SEED_REASON = "Fictional demonstration data"


@dataclass(frozen=True)
class SeedAccount:
    email: str
    display_name: str
    roles: tuple[str, ...]
    status: str = User.Status.ACTIVE
    purpose: str = ""


ACCOUNTS: tuple[SeedAccount, ...] = (
    SeedAccount(
        "admin@example.test",
        "Rowan Whitlow",
        (Role.ADMIN, Role.REVIEWER, Role.PUBLISHER, Role.MEMBER),
        purpose="System Administrator — every role",
    ),
    SeedAccount(
        "historian@example.test",
        "Eleanor Brennan",
        (Role.REVIEWER, Role.MEMBER),
        purpose="Family Historian — reviews genealogy, can't publish",
    ),
    SeedAccount(
        "editor@example.test",
        "Theo Marchetti",
        (Role.PUBLISHER, Role.MEMBER),
        purpose="Family Editor — publishes, can't review genealogy",
    ),
    SeedAccount(
        "contributor@example.test",
        "Priya Lindqvist",
        (Role.MEMBER,),
        purpose="Active Contributor",
    ),
    SeedAccount(
        "relative@example.test",
        "Casey Hale",
        (Role.MEMBER,),
        purpose="Casual Relative",
    ),
    SeedAccount(
        "adminonly@example.test",
        "Jordan Okafor",
        (Role.ADMIN, Role.MEMBER),
        purpose="Administrator without editorial roles (permission-boundary testing)",
    ),
    SeedAccount(
        "cousin@example.test",
        "Ngozi Okafor",
        (Role.MEMBER,),
        purpose="Member of the Okafor circle only (privacy-boundary testing)",
    ),
    SeedAccount(
        "suspended@example.test",
        "Morgan Thorne",
        (Role.MEMBER,),
        status=User.Status.SUSPENDED,
        purpose="Suspended Member",
    ),
)


ACCOUNT_PEOPLE = {
    "admin@example.test": "rowan",
    "contributor@example.test": "priya",
    "relative@example.test": "casey",
    "adminonly@example.test": "jordan",
    "cousin@example.test": "ngozi",
}


def _load_family(users: dict, generated: int = 0, standard: bool = False) -> None:
    from everybranch.genealogy.models import AccountLink
    from everybranch.genealogy.services import recompute_coverage, refresh_all

    from .family_minimal import build, build_circles_and_branches

    builder = build()
    if standard:
        from .family_standard import build as build_standard_family

        build_standard_family(builder)
    if generated:
        from .family_generated import generate

        generate(builder, generated)
    for email, key in ACCOUNT_PEOPLE.items():
        if email in users:
            AccountLink.objects.create(user=users[email], person=builder.people[key])
    build_circles_and_branches(builder, users)
    refresh_all()
    recompute_coverage()

    from .contributions_minimal import build as build_contributions

    build_contributions(users)

    from .scrapbook_minimal import build as build_scrapbook

    build_scrapbook(users)

    from .membership_minimal import build as build_membership

    build_membership(users)

    from .publishing_minimal import build as build_publishing

    build_publishing(users)

    from .printing_minimal import build as build_printing

    build_printing(users)

    from .handbook_minimal import build as build_handbook

    build_handbook(users)

    if standard:
        from .content_standard import build as build_standard_content

        build_standard_content(builder, users)
        refresh_all()


def _create_accounts(accounts) -> dict:
    users = {}
    for spec in accounts:
        user = create_user(
            email=spec.email,
            display_name=spec.display_name,
            password=DEV_PASSWORD,
            roles=spec.roles,
            reason=SEED_REASON,
            is_dev_seed=True,
        )
        if spec.status != User.Status.ACTIVE:
            set_status(user, spec.status, actor=None, reason=SEED_REASON)
        users[spec.email] = user
    return users


def load_empty() -> None:
    _create_accounts(ACCOUNTS[:1])


def load_minimal() -> None:
    users = _create_accounts(ACCOUNTS)
    _load_family(users)


def load_standard() -> None:
    """Everyday development and demos: ~150 people, 7 generations, 8 branches (SPEC §39)."""
    _load_family(_create_accounts(ACCOUNTS), standard=True)


def load_large() -> None:
    """Minimal, plus about 2,000 generated fictional relatives (performance checks)."""
    _load_family(_create_accounts(ACCOUNTS), generated=2000)


def load_stress() -> None:
    """Minimal, plus about 10,000 generated fictional relatives. Slow to build."""
    _load_family(_create_accounts(ACCOUNTS), generated=10000)


DATASETS: dict[str, Callable[[], None]] = {
    "empty": load_empty,
    "minimal": load_minimal,
    "standard": load_standard,
    "large": load_large,
    "stress": load_stress,
}
