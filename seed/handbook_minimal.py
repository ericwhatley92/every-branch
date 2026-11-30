"""Example family wiki pages (fictional, like all demonstration data)."""

from everybranch.handbook.models import WikiPage, WikiRevision

PAGES = [
    (
        "how-we-record-names",
        "How we record names",
        """These are the (fictional) Whitlow & Brennan family's conventions.

- Record a woman's **surname at birth** as her main surname, and add her **married surname**
  as another name. Both are searchable.
- **Brennan**, never "Brannan" or "Brenan" — the Kilcarra parish register spells it three
  ways, but the family always used *Brennan*.
- Nicknames go in as a *nickname* name: "Hal" for Harold, "Dot" for Dorothy.
- If you only know a first name, that's fine — add it, and leave the surname blank.
""",
    ),
    (
        "sources-we-trust",
        "Which sources we trust",
        """When records disagree, this is roughly the order we rely on them:

1. Civil birth, marriage and death registrations made at the time.
2. Church registers (baptisms are usually a few days after birth).
3. Census returns — good for places, but ages are often rounded.
4. Headstones — often carved years later; dates can be off by one.
5. Family memory — precious, and worth recording, but marked *unverified* until something
   backs it up.

Ask Eleanor (our family historian) if you're unsure. See also the
[guide to reviewing contributions](/family/help/reviewing-contributions/).
""",
    ),
]


def build(users: dict) -> None:
    eleanor = users.get("historian@example.test")
    for slug, title, body in PAGES:
        page = WikiPage.objects.create(
            slug=slug, title=title, body=body, created_by=eleanor, updated_by=eleanor
        )
        WikiRevision.objects.create(
            page=page, title=title, body=body, note="First version", edited_by=eleanor
        )
