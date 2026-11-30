"""Built-in guides: Markdown files in ``handbook/guides/``, shipped with the code so they're
reviewed and versioned with the features they describe.

Each file starts with a few ``key: value`` lines, then ``---``, then the guide:

    title: Adding a relative
    audience: members          (members | editors)
    summary: One sentence for the guide list.
    order: 30
    ---
    The guide in Markdown...
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from everybranch.core import richtext

GUIDES_DIR = Path(__file__).parent / "guides"
AUDIENCES = ("members", "editors")


@dataclass(frozen=True)
class Guide:
    slug: str
    title: str
    audience: str
    summary: str
    order: int
    body: str

    @property
    def html(self) -> str:
        return richtext.render(self.body)


def _parse(path: Path) -> Guide:
    text = path.read_text(encoding="utf-8")
    head, sep, body = text.partition("\n---\n")
    if not sep:
        raise ValueError(f"{path.name}: missing '---' after the header")
    meta = {}
    for line in head.splitlines():
        if line.strip():
            key, _, value = line.partition(":")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]  # title: "Privacy: who sees what" (quoted for the colon)
            meta[key.strip()] = value
    audience = meta.get("audience", "members")
    if audience not in AUDIENCES:
        raise ValueError(f"{path.name}: audience must be one of {AUDIENCES}")
    return Guide(
        slug=path.stem,
        title=meta["title"],
        audience=audience,
        summary=meta.get("summary", ""),
        order=int(meta.get("order", 100)),
        body=body.strip(),
    )


@lru_cache(maxsize=1)
def all_guides() -> tuple[Guide, ...]:
    guides = [_parse(p) for p in GUIDES_DIR.glob("*.md")]
    return tuple(sorted(guides, key=lambda g: (g.audience != "members", g.order, g.title)))


def get(slug: str) -> Guide | None:
    return next((g for g in all_guides() if g.slug == slug), None)
