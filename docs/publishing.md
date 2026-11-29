# Public website and publishing

Code: `everybranch/publishing/`. Decisions: ADR-0003 (public life pages).

## The rule

The public website **never reads private records**. It renders only `PublishedRevision` snapshots that a publisher approved.

1. A member presses **Share on the public website** on an article, recipe, photograph or a deceased relative's life page.
2. EveryBranch builds a **frozen snapshot** of exactly what would be shown (`publishing/snapshots.py`) and a **privacy checklist**:
   - **Blockers** (can't be requested or approved): living person's life page; restricted or circle-only item; hidden item; a photo showing a child or restricted person; documents (only photographs).
   - **Warnings** (publisher must tick "I've read the privacy notes"): living relatives' faces in a photo, living people named in text, uncertain facts, bylines without the author's request.
3. A **publisher** sees the exact preview, the checklist, and the changes since the published version, then publishes or declines. Privacy is **re-checked at approval**, in case something changed after the request.
4. Approval creates an immutable revision at a **permanent URL** (`/stories/…`, `/kitchen/…`, `/history/…`, `/photos/…`). Images are copied to a separate, metadata-free public file.
5. **Unpublishing** removes the page and its image from the site immediately. Copies already downloaded or cached by other sites are outside the application's control.

Editing the private original changes nothing publicly until a new revision is approved.

## How people appear publicly

| Who | Shown as |
|---|---|
| Deceased relative | name, life years; linked if they have a public life page |
| Living adult | "a living relative" |
| Child, or restricted person | left out entirely; photos showing them can't be published |
| Article author | their name only if they requested publication themselves; otherwise "a family member" |

## Public pages

Home (featured published items), Our History, Stories, Family Kitchen (with print layout), life pages, photographs, search (published content only), `sitemap.xml`, `robots.txt`. Pages carry OpenGraph/Twitter metadata for link previews.

## Rich text

Articles are written in a small Markdown subset, rendered and then sanitized with an allow-list (`core/richtext.py`, nh3). Scripts, styles, iframes, event handlers and `javascript:` links are removed.
