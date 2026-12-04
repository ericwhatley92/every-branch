# EveryBranch — Implementation Checklist

Legend: `[ ]` not started · `[~]` in progress · `[x]` done **and verified** (tests passing, per spec §52 Definition of Done) · `[-]` deferred (see Backlog)

Slice numbering follows `docs/PROPOSAL.md` §8.

## Planning
- [x] Capture product spec in repo (`docs/SPEC.md`)
- [x] Architecture proposal drafted (`docs/PROPOSAL.md`)
- [x] Owner answers open questions (PROPOSAL §10)
- [x] Stack decision recorded as ADR-0001
- [~] Privacy model recorded as ADR-0002 (proposed, awaiting owner confirmation)
- [x] Public life pages (ADR-0003), synthetic demo media (ADR-0004)

## Slice 0 — Foundation
Verified 2026-11-29: `make test` 68 passed · `make e2e` 4 passed · `make lint` clean.

- [x] Dockerfile + compose (db, web), Makefile, `.env.example` (worker service deferred until the first background job)
- [x] Django project, settings split (development/test/production), production guardrails (secret key, no devtools, SMTP, secure cookies)
- [x] Design tokens, base layouts: public / member / editorial, error pages, demo notice
- [~] Self-hosted web fonts (system font stacks for now; vendor OFL fonts with slice 1)
- [x] User model (email login, status), additive roles, sign in/out, password reset & change, Axes lockout (case-insensitive)
- [x] Suspension ends sessions immediately; seeded accounts refused in production
- [x] Database email backend + dev inbox
- [x] Policy module: roles → capabilities, `require_cap`, capability-driven navigation, audit visibility rules
- [ ] Policy: scoped visibility querysets + redaction presenters (lands with the first protected records in slice 1)
- [x] AuditEvent (append-only DB trigger, secret scrubbing) + Audit History viewer (admin: all; reviewer: genealogy only)
- [x] Dev toolbar + dev page (switch seeded user, inbox, reset with typed confirmation) — dev/test only
- [x] `seed` command with `empty` and `minimal` datasets + seeded accounts (`create_admin` for real deployments)
- [~] Seeded `applicant@` / `invited@` accounts (need access requests + invitations, slice 4)
- [x] pytest, Playwright, ruff wired to `make` targets (mypy deferred)
- [x] Security headers: CSP, frame/nosniff/referrer, `private, no-store` for signed-in responses
- [x] README quick start

## Slice 1 — Genealogy archive (read)
- [x] FuzzyDate value object + parser + display + sort bounds (no invented Jan 1)
- [x] Person, PersonName, Fact (claims), ParentChild, Union, Place; preferred-claim constraints
- [x] Source, Repository, Citation (supports / contradicts / mentions; original vs derivative vs testimony)
- [x] Derived relationships (full/half/adoptive/step siblings, inferred step-parents, children by co-parent)
- [x] Integrity: self-parent, duplicates, cycles (service check + DB trigger); unusual cases as warnings
- [x] Family circles (ADR-0002): coverage from the tree, memberships, stewards; privacy tiers incl. daily-refresh function
- [x] Single privacy policy: Python per-record + SQL for lists/search, tested to agree for every person
- [x] Person profile + timeline + alternative claims + evidence; restricted facts/sources for privileged viewers only
- [x] People directory: name/year/place/status/branch filters, sort, trigram-indexed search at each disclosure level
- [x] Bounded tree traversal + server-side layout; pedigree collapse shown once with references
- [x] Tree UI: ancestors/descendants/immediate family, 1–8 generations, focal switch, zoom/pan, dashed unverified edges, "hide unverified", list view
- [x] Branches (descendants / ancestors / curated) + branch pages + directory filter
- [x] Assigned usernames (`first.last`, numbered on collision; ADR-0005)
- [x] `minimal` dataset: ~49-person fictional family covering the SPEC §40 edge cases, two circles, four branches, 13 sources
- [x] `standard` dataset (`make reset`, now the dev default): 151 people over 8 generations, 8 branches, 234 fictional sources, 56 photos/documents, 27 recipes, 31 stories/articles, 12 mysteries, 24 pending contributions; edge cases incl. a foundling, half-siblings, divorce, infant deaths, a disconnected census household and a distant-cousin marriage (tested)
- [ ] Daily `refresh_tiers` scheduling (needs the background worker; function exists and is tested)

## Slice 2 — Genealogy collaboration
Verified 2026-11-29: `make test` 229 passed · `make e2e` 7 passed · `make lint` clean. See docs/contribution-workflow.md.

- [x] ChangeSet / ProposedChange / Message; 7 operations (add/correct fact, add relative, parent link, partners, name, source)
- [x] "Add to Our Book" forms in plain language, with "How do you know?" and source capture; drafts
- [x] Integrity errors block submission and approval; warnings shown; possible-duplicate warning when adding a relative
- [x] Review queue, current-vs-suggested view, needs-info loop with email, replies, partial approval
- [x] Preferred / alternative / replace modes, confidence, "mark both disputed"
- [x] Stale detection (row versions) with explicit acknowledgement; transactional apply; audited revert
- [x] My Contributions; profile "Suggest a correction" / "Add to this life page" links; genealogy audit entries
- [x] Seeded contributions in every workflow state (incl. stale, disputed, reversed, invalid-cycle proposals)
- [ ] Larger seeded volume (~20 pending) with the `standard` dataset

## Slice 3 — Family scrapbook
Verified 2026-11-29: `make test` 255 passed · `make e2e` 8 passed · `make lint` clean. See docs/scrapbook.md.

- [x] Media upload pipeline: content-sniffed validation (JPEG/PNG/GIF/WebP/TIFF/PDF; SVG refused), size and decompression-bomb limits, byte-exact originals, metadata-free display copies and thumbnails, files served only through an authorizing view
- [x] Family Album with person tagging: suggested → confirmed, unidentified people described in words, "help identify" filter
- [x] Memories & stories (labelled as recollections), recipes (original card, credited relative, print layout), family mysteries with status and resolution
- [x] Item privacy (ADR-0002 §4): members / circle / restricted, a photo is only as visible as the most protected person in it, one SQL rule for lists, pages, files and dashboard
- [x] Comments (edit own), reports, moderation queue, hide/restore with audit history
- [x] Member dashboard ("Recently Added to Our Book"), life pages list scrapbook items, Add to Our Book entry points
- [x] Synthetic demo image generator + scrapbook seed content (18 images, 6 memories, 6 recipes, 6 mysteries, reports)
- [ ] HEIC (iPhone) photos — needs pillow-heif; currently refused with a clear message
- [ ] Face-region tagging on the image itself (positions are described in words for now)
- [ ] Rich-text formatting in stories (plain paragraphs for now; sanitized rich text arrives with articles in slice 5)

## Slice 4 — Membership & administration
Verified 2026-11-29: `make test` 285 passed · `make e2e` 9 passed · `make lint` clean. See docs/membership.md.

- [x] Access requests (honeypot, per-connection rate limit, no duplicates): approve → invitation, decline, ask for more information; requester emails
- [x] Invitations: single-use hashed tokens, configurable expiry, resend (old link dies), revoke, status list; accept → account, roles, circles, life-page link
- [x] Member invitation links with sponsored approval by default (setting); approval by administrators or stewards of the new member's circle
- [x] Copy-and-paste invitation message (editable, copy buttons; link shown once, never stored)
- [x] Member management: roles (audited; admins can't demote themselves), suspend/restore/deactivate, username reassignment, unlink
- [x] "This is me" requests confirmed by administrators
- [x] Family circles: create/edit anchors, coverage recompute, members and stewards; stewards manage their own circle only
- [x] Application settings (family name, invitation lifetime, approval rule, invitation limit), audited
- [x] Seeded states: pending / needs-info / approved / declined requests; active / accepted / expired / revoked invitations; account awaiting approval; pending "This is me"

## Slice 5 — Public website & publishing
Verified 2026-11-29: `make test` 309 passed · `make e2e` 9 passed · `make lint` clean. See docs/publishing.md.

- [x] Articles (Markdown → sanitized HTML), draft/shared, edit history, featured photo, linked people
- [x] Publication requests with frozen snapshots; privacy checklist (blockers + warnings needing acknowledgement); re-checked at approval
- [x] Immutable published revisions at permanent URLs; changes-since-published diff; unpublish (page and image gone)
- [x] Public life pages for deceased ancestors (ADR-0003), public recipes with print layout, public photos, articles
- [x] Living relatives never named (shown as "a living relative"); children omitted and their photos unpublishable; author bylines only with the author's consent
- [x] Public home, Our History, Stories, Family Kitchen, search over published content only, OpenGraph/Twitter metadata, sitemap.xml, robots.txt
- [x] Separate metadata-free public image copies
- [x] Seeded: draft, waiting, published (incl. second revision), unpublished, rejected
- [ ] Consent records for naming living people in published text (currently: warning + publisher acknowledgement)

## Slice 6 — Printing & preservation
Printing runs in a separate worker (`manage.py run_worker`, Compose `worker` service) so the website can run on Vercel. See docs/deployment.md.

- [x] Job queue in Postgres (`SKIP LOCKED`), worker with retries, daily privacy-tier refresh, Print and Export page with auto-refresh, owner-only downloads
- [x] Three print privacy modes (publicly approved / deceased only / everything I may see) applied per person; restricted facts never printed; contributor names only in the "everything" mode
- [x] Pedigree charts: 4 generations per landscape page, numbered continuation charts, pedigree collapse references, dashed unverified links, no shrinking
- [x] Descendant charts (outline that paginates naturally, continuation notes), family group sheets, genealogical register (numbered, by generation, sources)
- [x] Family book: cover with edition/date/privacy mode, contents with page numbers, introduction, charts, group sheets, biographies with confidence labels, photos, memories, recipes, articles, sources, research notes, surname index incl. maiden/married names with correct page numbers (tested), US Letter with binding margins
- [x] Full archive export: JSON-Lines per record type, original media, GEDCOM, manifest with checksums, README; contributors by name only (no emails/password hashes, tested); audited
- [x] GEDCOM 5.5.1 export (approximate dates, adoption, alternate names, confidence notes) respecting privacy modes
- [x] Backup & restore + maintainer handover docs (docs/backup-and-restore.md)
- [x] Production configuration: DATABASE_URL, S3-compatible storage, WhiteNoise, Redis cache, CSRF origins, vercel.json, requirements.txt export
- [-] Tiled poster charts (future, per SPEC §35)
- [ ] Restore procedure exercised end-to-end against a production-like stack (slice 7)

## Owner feedback after slice 6 (2026-11-29)
- [x] Dev "inbox" relabelled "All sent emails" (dev-only global outbox viewer, not a per-user inbox)
- [x] Grouped side navigation for Our Family / Editor's Desk (Explore · Scrapbook · Contribute · You), only the current page highlighted, collapses on small screens
- [x] Family tree drawn top-to-bottom: ancestors above the focal person, descendants below
- [x] Tree navigation without page reloads: selecting a person opens a side panel; re-centring, view and generation changes swap the tree in place with browser history; drag to pan, buttons / Ctrl+wheel to zoom; opens at a readable size around the focal person
- [x] Fill gaps from the tree: "+ Add a parent" boxes for missing parents (contributors only, people they fully see), "+ Parent / Child / Partner" in the panel, quick-add dialog with duplicate check, own pending suggestions shown as "waiting for review" boxes, "approve now" for family historians — still through the review workflow (tested, incl. e2e)
- [x] Mouse-wheel zoom on the tree diagram
- [x] In-place editor in the tree's person panel: birth and death date/place suggested as reviewed corrections (or new details), "approve now" for historians; links to add other events, names, sources, stories, photos and recipes about that person (tested)
- [x] Branch management in the Editor's Desk for family historians: create (descendants / ancestors / hand-picked), edit, remove; audited; "Edit this branch" on branch pages (tested)

## Bug hunt (2026-11-29)
- [x] Restricted parent-child links and partnerships hidden in the tree, sibling/step-parent inference, published pages, printouts and shared GEDCOM files (were only hidden on life pages)
- [x] Contribution pages no longer show restricted facts or contact details; contact type offered only to privileged members
- [x] Publishing refuses a request whose record changed since it was reviewed (previously published the stale snapshot)
- [x] Malformed ids in query strings/forms give 404 instead of a server error; `next` redirects restricted to this site
- [x] Account unlinking audited; unknown roles and malformed circle actions refused
- [x] Approve/reject/revert re-read the change under a lock (no double decisions); reverting an added source removes it
- [x] Tree: "continue" arrows inside the SVG work; list view shows gaps/pending properly; quick-add "approve now" is atomic
- [ ] Reverting a correction after a later correction was accepted should warn (staleness check) — follow-up

## Final bug hunt (2026-11-30)
- [x] Relationship calculator never walks through people shown as "Private", and "half-" only counts parents the viewer can see
- [x] Former spouses called "former husband/wife"; unmarried partners "partner"
- [x] GEDCOM: repeated events (two occupations, residences) import instead of failing; links pass the same integrity checks as any new relationship; only accepted records count as existing; people not shown in the preview are always added as new; imports locked against double-submit; only touched people refreshed
- [x] Merge: shared partnerships not doubled; undo restores only what merge changed; earlier merges into the duplicate follow to the survivor; clashing rows (a photo tagged with both) kept in the merge record and restored on undo; merged ids resolved wherever a person is picked
- [x] Tree: lifting one finger after a pinch keeps panning
- [ ] Mouse wheel over the tree zooms (as requested) and so can't scroll the page there — revisit if it gets in the way
- [ ] Duplicate suggestions scan each surname group pairwise; fine for family-sized archives, move to a background job beyond ~10k people

## Mobile polish (2026-11-29)
- [x] Header folds into a Menu button on phones (one row instead of a third of the screen)
- [x] Tree on phones: options summarised in one line, readable starting zoom, pinch-to-zoom, wrapping legend, finger-sized buttons, compact bottom-sheet panel
- [x] Take a photo: on phones and tablets the upload form offers the camera directly
- [x] Sidebar and option panels fold on small screens and re-fold after in-place updates (tested at 375 px in the browser suite)

## Bug hunt 2 (2026-11-29)
- [x] Branch membership and family books ignore restricted relationships (graph walks take `shown_only`)
- [x] Only an item's owner (or a moderator) can link people to stories/recipes/mysteries; suggested photo tags no longer hide a photo — only confirmed ones count
- [x] Directory "sort by birth" orders by full date / year / not at all, matching what each row may show
- [x] Access requests lock and refuse a second decision (no "declined" email after approval)
- [x] Same-page updates: works with older browsers' submit buttons; failed saves keep what was typed and show an error; 30 s timeout; Back after an in-page link
- [x] Wiki page titled "New" opens; over-long usernames refused; stale "running" print jobs requeued after 30 min
- [x] Rate limits use the visitor's real address behind a proxy (`TRUSTED_PROXY_COUNT`; also for login lockouts)
- [x] Help links to Editor's Desk guides hidden from members who can't read them
- [ ] Strip metadata from uploaded PDFs (documented as a known limitation in docs/security.md)

## Slice 7 — Hardening
- [x] Automated accessibility audit over public, member, editorial, life-page and tree pages (lang, titles, one h1, skip link, labels, accessible names, alt text, unique ids) — docs/accessibility.md
- [ ] Manual accessibility pass with a screen reader and keyboard (checklist in docs/accessibility.md; needs a person)
- [x] Public privacy policy (`/privacy/`) and accessibility statement (`/accessibility/`), linked from every footer; plain language (tested)
- [ ] Owner review of the privacy and accessibility pages before real family records go in (they describe the software's behaviour, not legal advice); sign-in records have no automatic expiry yet
- [x] Authorization matrix: every URL walked — anonymous visitors sent to sign in, members refused the Editor's Desk, bogus ids never 500; unclassified new URLs fail the test
- [x] Security review written up (docs/security.md): CSP/headers, no-store caching, lockouts, upload validation (existing fuzz cases), sanitised rich text, sandboxed PDFs, production guards; HSTS preload opt-in
- [x] `large` (~2,000) and `stress` (~10,000) generated fictional datasets; query-count and time budgets tested on a generated family
- [x] Production Docker image (`--target production`): non-root, no dev deps or tests, static collected, gunicorn; `check --deploy` clean
- [x] Production deployment guide (docs/deployment.md, incl. container-only option)
- [ ] External penetration test before real family data (needs a third party)

## Faster test suite (2026-11-29)
- [x] The fictional family is seeded once per test worker (each test rolls back), not once per test; tests that commit for real restore it afterwards
- [x] Tests run in parallel with pytest-xdist (`make test`; `WORKERS=1` for serial)
- [x] Faster test loop (owner request 2026-12-02): test databases and seeded test media kept between runs and rebuilt when migrations or demo data change; `make test-file`, `make test-changed` (tests for changed apps only), `make test-fresh`; `make e2e ARGS=...` (verified: full suite ~120s → ~80-90s, one file ~17s → ~5s)
- [x] Faster tests, round 2 (owner request 2026-12-03): tests that wiped the database now run in a rolled-back transaction (one worker's reused database had been left empty every run); the 400-person performance family is built once; production-settings checks share one process; editing test files no longer rebuilds the test databases; browser tests restore the seeded family from an in-database snapshot instead of reseeding (~7 s each), and the browser image no longer reinstalls Chromium on code changes (verified: `make test` 88s → 53-56s, browser tests 166s → 63s)
- [x] Impact-gauged testing (owner request 2026-12-03): `tools/test_impact.py` maps imports, templates, static files and app tests; `make test-changed` runs minimum (1 step), medium (4 steps) or full by gauge or `SCOPE=`; `make test-impact` explains (tested)
- [x] Graded test levels (owner request 2026-12-03): 0 focused, 1 direct, 2 near, 3 neighbourhood, 4 wide, 5 broad, 6 full; each changed file weighed (test 0 … model/migration 4, shared 6), raised for many files, full when a level would reach most of the suite anyway (tested)
- [x] Tree partners and cousins (owner requests 2026-12-03): partners as selectable boxes beside each person in every diagram view (switchable, never revealing a parent hidden by a restricted link, within the box cap); "Aunts, uncles & cousins" view from each grandparent; selecting a person no longer shifts the diagram, so double-click works (tested)
- [x] Security review and Web Server SRG V4R5 assessment (owner request 2026-12-03): docs/security/; fixed input length limits, public-mode GEDCOM leak, password-reset/invitation/access-request rate limits, GEDCOM line forging, featured-photo title leak, tokens in the error log, access-request email content; security.txt; Dependabot (tested)
- [x] Confirm REDIS_URL is set in Vercel (rate limits hold across instances only with Redis) — confirmed by the owner, 3 Dec 2026
- [x] Decide session limits (SRG asks for ≤8 h absolute and an idle timeout) — decided 3 Dec 2026: keep 14 days, recorded as an accepted risk
- [ ] Sign-in lockout per IP (password spraying); alerts on lockouts and new error reports
- [x] Life page "The world in their lifetime" (owner request 2026-12-03): curated, well-established world/country/US-state events and everyday changes (`genealogy/world_events.py`), matched to the person's visible birth/death years and places, local events first; recomputed on every view so corrections flow through; full access only; no guessed lifespan without a death date (tested)
- [x] Full suite: ~31 minutes → ~1.5 minutes (653 passed)

## Slice 8 — Help & internal wiki (requested by owner 2026-11-29)
Verified 2026-11-29: `make test` 681+ passed (parallel, ~1.5 min) · lint clean.
- [x] In-app help (Help in the sidebar, `/family/help/`): getting started, using the tree, adding relatives and correcting details, scrapbook, privacy, inviting and printing — Markdown files in `everybranch/handbook/guides/`, reviewed with the code; every internal link tested
- [x] "Who can do what": generated from the capability map (a test fails if a capability has no plain-language description), shows the viewer's own roles, where to find each thing, and circles/stewards
- [x] Editor's Desk guides (shown only to editorial roles): reviewing contributions, publishing and moderation, members/circles/branches, exports and the audit history
- [x] Family wiki: members read, editorial roles write; Markdown sanitised (tables now allowed site-wide); every version kept and viewable; edits audited; two fictional example pages seeded
- [x] Contextual "Help: …" links on 15 key pages (`{% help_link %}` refuses unknown guide names)

## Backlog (deferred, intentionally)
- [x] Relationship calculator (How Are We Related?, life pages, tree panel): blood relations to any degree, half-relations, adoption noted, spouse, in-laws and step-family, path shown; follows only relationships the viewer may see
- [x] GEDCOM import (Editor's Desk, family historians): preview with suggested matches, per-person add/match/skip, imported as unverified and cited to the file, living privacy applied, audited, one-step undo (tested, incl. round trip of our own export)
- [x] Duplicate merge workflow (Editor's Desk → Possible Duplicates): nickname-aware suggestions, side-by-side compare, merge moves every linked record (facts as alternative claims), refuses unsafe merges, old address redirects, "different people" remembered, exact undo, audited (tested)
- [-] Tiled poster charts
- [-] Cookbook generator
- [-] Oral histories (audio/video)
- [-] Historical maps, anniversaries, newsletter, memory prompts
- [-] Multi-circle privacy scopes, per-user access-grant UI
- [-] Circle groups & reunions: stewards define smaller groups within a circle (e.g. a reunion committee or one household line), organize a family reunion (date, place, RSVP), and email the circle or group members (respecting each member's email preferences, unsubscribe, rate-limited, audited). Requested by owner 2026-11-29; see ADR-0002 §7
- [-] Admin TOTP / 2FA
- [x] Tree and names (owner requests 2026-12-02): default "Ancestors & descendants" view with siblings beside the focal person; "+ Add a child" boxes like "+ Add a parent", with a remembered show/hide switch; + Parent/Child/Partner in Immediate family; "Goes by" nicknames shown with the name (full access only, like other names) and entered when adding someone (tested)
- [x] Correcting names (owner request 2026-12-02): "Correct a name" change (any recorded name: spelling, middle name, title, suffix), reviewed and reversible like other corrections; first/middle/last and "Goes by" in the tree's Edit details; "correct" links on the life page; "Approve now" ticked by default for family historians on every contribution form and in the tree (tested)
- [x] Middle name in the tree's quick-add pop-up; "Connect to someone already in the tree" in the tree's Edit details (tested)
- [x] Start the family tree / add someone new (owner found the gap on the live site, 2026-12-02): an empty tree offers "Add the first person"; Add to Our Book offers "Add someone new" (not connected to anyone yet). Same reviewed add-person change, approve-now for family historians, duplicate check, undo; "This is me" uses the account-link request, confirmed at once for administrators (tested)
- [x] Inviting open to everyone (owner request 2026-12-03, ADR-0005 amended): any active member can invite; member invitations activate straight away (migration `membership.0002`, setting can turn approval back on); "+ Invite a Relative" button on top of the member menu, "Bring the family in" dashboard banner, "Invite … to join" on living, unlinked adults' life pages (pre-fills the name; the account link is then a request an administrator confirms) (tested)
- [x] Shared group invitation links (owner request 2026-12-03, ADR-0005 amended): any member makes one link for a family chat (24 hours and 10 people by default; at most 7 days and 50 people; 3 working per member); joiners give name, relationship, email and password, confirm their email before any account exists (button, not a bare link), and join with no family circle; cancel by sharer or administrator (also stops unconfirmed attempts); per-connection rate limit and honeypot; who used each link on Invite a Relative and the Editor's Desk; "Joined through X's shared link" on the member page; settings switch turns them all off (tested)
- [ ] Confirm hello@everybranch.com forwarding (NameBright Email Forwards -> owner's inbox, set up 2026-12-02): first test message hadn't arrived yet. Send from an account other than the destination and check Junk; if it never arrives, use a forwarding service (ImprovMX / ForwardEmail) via MX records
- [x] Error capture for the live site (requested by owner 2026-12-02; built in, no outside service; Editor's Desk -> Records -> Error Log; tested): record unexpected errors (web and PDF worker) with time, page, error and stack trace so they can be debugged later; the error page shows a short reference code the person can quote. Must go through the privacy rules: no form contents, cookies, passwords, file contents or private family details in reports; signed-in people identified only by account id. Options: Sentry (`send_default_pii=False` plus scrubbing) or a small built-in error log viewable by administrators. Today errors only reach Vercel/Fly logs, which expire
