"""Who may see scrapbook items: photos, documents, memories, recipes, mysteries (ADR-0002 §4).

One SQL definition, ``visible_items``, is used for lists, detail pages, file downloads, search and
the dashboard alike, so they can't disagree.

Rules for a viewer who can use the archive:
* the person who added an item always sees it;
* otherwise it must not be hidden by a moderator, its visibility must allow the viewer
  (all members / the viewer's circle / restricted: the people it's about), and
* it must not be about anyone the viewer may not see at all: a living child outside the
  viewer's circles, or an individually restricted person. A photo is only as visible as the
  most protected person in it.
Genealogy reviewers and administrators see everything, including hidden items (to moderate).
"""

from django.db.models import Exists, OuterRef, Q, QuerySet

from everybranch.genealogy.models import Person, PersonCircle, PrivacyTier, Visibility

from .capabilities import Cap, has_cap
from .people import Viewer

# Relations from each item model to the people it is about.
PEOPLE_PATHS = {
    "MediaItem": ("person_tags__person",),
    "Memory": ("people",),
    "Recipe": ("people", "credited_person"),
    "ResearchQuestion": ("people",),
}


def hidden_people(viewer: Viewer) -> QuerySet[Person]:
    """People this viewer may not see even as a name: their presence hides an item."""
    if viewer.archive_wide:
        return Person.objects.none()
    covered = Exists(
        PersonCircle.objects.filter(person=OuterRef("pk"), circle_id__in=list(viewer.circle_ids))
    )
    hidden_minor = (
        Q(privacy_tier=PrivacyTier.MINOR) & ~Q(covered) & ~Q(pk__in=list(viewer.cared_for_ids))
    )
    hidden_restricted = Q(visibility=Visibility.RESTRICTED)
    qs = Person.objects.filter(hidden_minor | hidden_restricted)
    if viewer.person_id:
        qs = qs.exclude(pk=viewer.person_id)
    return qs


def visible_items(viewer: Viewer, model) -> QuerySet:
    from everybranch.scrapbook.models import ItemVisibility, Moderation

    if not viewer.can_view_archive:
        return model.objects.none()
    qs = model.objects.all()
    if viewer.archive_wide:
        return qs
    paths = PEOPLE_PATHS[model.__name__]
    own = Q(added_by_id=viewer.user_id)
    allowed = Q(visibility=ItemVisibility.MEMBERS) | Q(
        visibility=ItemVisibility.CIRCLE, circle_id__in=list(viewer.circle_ids)
    )
    if viewer.person_id:
        about_me = Q(pk__in=[])
        for path in paths:
            about_me |= Q(pk__in=model.objects.filter(**{path: viewer.person_id}).values("pk"))
        allowed |= Q(visibility=ItemVisibility.RESTRICTED) & about_me
    hidden = hidden_people(viewer)
    about_hidden = Q(pk__in=[])
    for path in paths:
        about = {f"{path}__in": hidden}
        if path.startswith("person_tags"):
            # Only confirmed tags count: anyone may *suggest* a tag, and a suggestion mustn't
            # be able to hide someone else's photo from the family.
            about["person_tags__status"] = "confirmed"
        about_hidden |= Q(pk__in=model.objects.filter(**about).values("pk"))
    return qs.filter(own | (allowed & Q(moderation=Moderation.VISIBLE) & ~about_hidden))


def can_see_original(viewer: Viewer, item) -> bool:
    """Original uploads may carry location metadata; only the uploader and archive-wide roles
    get them. Everyone else gets the metadata-free display copy (SPEC §24)."""
    return viewer.archive_wide or item.added_by_id == viewer.user_id


def can_edit(user, item) -> bool:
    return item.added_by_id == user.pk or has_cap(user, Cap.MODERATE)


def can_moderate(user) -> bool:
    return has_cap(user, Cap.MODERATE)
