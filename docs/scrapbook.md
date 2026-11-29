# Family scrapbook and file storage

Code: `everybranch/scrapbook/`, privacy rules in `everybranch/policy/items.py`.

## What it holds

| Section | Model | Notes |
|---|---|---|
| Family Album | `MediaItem` + `PersonTag` | photographs, documents (PDF), recipe cards; people identified by name or described ("man with a hat, back row") |
| Life Stories | `Memory` | memories and family stories; always shown as the teller's recollection |
| Family Kitchen | `Recipe` | credited relative vs contributor, original card, informal measurements, print layout |
| Family Mysteries | `ResearchQuestion` | open → in progress / awaiting → resolved / inconclusive, with resolution notes |
| Conversation | `Comment`, `Report` | comments everywhere; reports go to moderators |

Scrapbook items are shared immediately. They never change the genealogy record. Use **Add to Our Book → family tree** for that, where a reviewer can cite a memory as evidence.

## Who can see an item

Visibility is one of *all family members*, *one family circle*, or *restricted* (the person who added it, the people it's about, and family historians). On top of that:

- an item about someone the viewer may not see at all (a child outside their circles, or a restricted person) is hidden from that viewer, so **a photo is only as visible as the most protected person in it**;
- moderator-hidden items are visible only to their author and to moderators;
- genealogy reviewers and administrators see everything.

`visible_items(viewer, Model)` implements this once in SQL. It's used by lists, detail pages, file downloads, the dashboard and life pages. A test checks that every list and detail page agrees for several viewers.

## Files

- Uploads are identified by **content** (Pillow / PDF signature), never by file name or browser-supplied type. SVG is refused, since it can carry scripts. Limits: 25 MB (`MAX_UPLOAD_MB`), 60 megapixels.
- The **original** is kept byte-for-byte under a random name, with its SHA-256 recorded. Originals can contain camera and GPS metadata, so only the uploader and archive-wide roles can download them.
- Members are served a **display copy** (≤2000 px) and **thumbnail** (≤480 px), re-encoded as JPEG with all metadata removed.
- There is **no public media URL**. Every file goes through `/family/files/<id>/<variant>/`, which applies `visible_items` and returns 404 for anything the viewer can't see. PDFs are sent with a `sandbox` Content-Security-Policy.
- Storage uses Django's storage API: the local folder `var/media` in development, object storage (S3-compatible or Vercel Blob) in production; see docs/deployment.md.
- `make reset` removes uploaded files along with the database contents.

## Moderation

Members report content or comments. Moderators (the Administrator role) see open reports under **Editor's Desk → Content Moderation** and can hide the item, resolve another way, or dismiss. Hiding and restoring are recorded in the audit history.
