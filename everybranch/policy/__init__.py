"""Authorization and privacy policy.

This package is the single home for "who may do or see what". Views, templates, search,
printing and exports ask the policy; they never encode rules themselves. See
docs/PROPOSAL.md §5 and docs/adr/0002-privacy-model.md.
"""

from .capabilities import (
    ROLE_CAPABILITIES,
    ROLE_DESCRIPTIONS,
    Cap,
    Role,
    capabilities_for,
    has_any_cap,
    has_cap,
)
from .decorators import require_cap

__all__ = [
    "ROLE_CAPABILITIES",
    "ROLE_DESCRIPTIONS",
    "Cap",
    "Role",
    "capabilities_for",
    "has_any_cap",
    "has_cap",
    "require_cap",
]
