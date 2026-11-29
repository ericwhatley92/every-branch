"""Assigned usernames (ADR-0005): ``first.last``, never chosen by the account holder."""

import re
import unicodedata

SUFFIXES = frozenset({"jr", "sr", "ii", "iii", "iv", "v"})
MAX_LENGTH = 150


def base_username(display_name: str) -> str:
    folded = unicodedata.normalize("NFKD", display_name or "").encode("ascii", "ignore").decode()
    words = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in folded.split()]
    words = [w for w in words if w]
    while len(words) > 1 and words[-1] in SUFFIXES:
        words.pop()
    if not words:
        return "member"
    if len(words) == 1:
        return words[0][:MAX_LENGTH]
    return f"{words[0]}.{words[-1]}"[:MAX_LENGTH]


def assign_username(display_name: str, taken) -> str:
    """First free variant of the base name: ``john.hale``, ``john.hale2``, ``john.hale3``...

    ``taken`` is a callable returning True if a username is already in use.
    """
    base = base_username(display_name)
    candidate, n = base, 1
    while taken(candidate):
        n += 1
        candidate = f"{base}{n}"
    return candidate
