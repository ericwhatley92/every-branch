# EveryBranch — Architecture Proposal and Implementation Plan

Status: **Draft for owner review** (2026-11-29). Nothing here is committed to until the open questions in §10 are answered.
Companion documents: `docs/SPEC.md` (the product vision, verbatim), `docs/CHECKLIST.md` (implementation tracking).

---

## 1. Understanding of EveryBranch

EveryBranch is a **family archive that reads like a book and works like a research notebook**. Most people will come to browse, remember and share. A few will check facts and cite evidence. A few will curate what the public sees. The product works when:

- A grandmother can upload a photo of a recipe card and tell its story **without learning what a "claim" or "citation" is**.
- A family historian can record that two documents disagree on a birth year, keep both, pick one as preferred and explain why, **without that uncertainty disappearing** from charts and printed books.
- Nothing private leaks: not through the tree, search, a PDF, a cached page or a guessable file URL. Being related to someone gives you no access to their records.
- The archive **outlives the software**. A future maintainer, or a cousin with a ZIP file, can read everything without EveryBranch.

The two layers in spec §21 drive the architecture:

| Layer | Examples | Write path | Visible to members |
|---|---|---|---|
| **Historical record** | people, names, vital facts, relationships, burial, preferred claims | Proposal → review → transactional apply | After approval |
| **Family scrapbook** | memories, stories, photos, recipes, comments | Direct write, moderated afterwards | Immediately |
| **Public site** (third, orthogonal) | articles, recipes, photos, excerpts | Publication request → publisher approval → **frozen snapshot** | Public, from the snapshot only |

The spec has three independent axes, and each must stay a separate field in the code: **approval status** (is it in the archive?), **confidence** (how sure are we?) and **visibility/publication** (who may see it?).

### 1.1 Primary user journeys

| Who | Journey |
|---|---|
| Visitor | Home → reads an ancestor article → opens a published recipe → prints it → "Request access" form → confirmation page |
| Admin | Access Requests → reviews connection note → Approve (an invitation is generated and emailed) → sees status "Invited" → later "Accepted" |
| New relative | Opens invite link → sets name and password → (optionally confirms "this is me" in the tree) → lands on the Family Dashboard with a short "start here" panel |
| Casual member | Dashboard → "Recently Added to Our Book" → a photo of Grandma → adds a memory under it → identifies a cousin in the photo |
| Active contributor | Finds great-grandfather in the directory → "Suggest a correction" on his birth date → attaches a headstone photo → tracks it in My Contributions → answers the reviewer's question |
| Family historian | Review queue → compares current vs. proposed and the evidence → approves one item as an alternative claim, rejects another → marks preferred, sets "disputed" → audit trail written |
| Family editor | Writes an article about the family farm → submits for publication → publisher checklist flags a living cousin in a photo → swaps the image → publishes |
| Any member | Print & Export → picks themself, "ancestors, 5 generations", sections → gets a dated PDF book with surname index |

---

## 2. Recommended Technology Stack

### 2.1 Recommendation: Python/Django modular monolith, server-rendered, on PostgreSQL

| Concern | Choice | Why |
|---|---|---|
| Backend | **Django 5.2 LTS** on Python 3.12+ | Mature auth, sessions, CSRF, migrations, ORM, forms, admin escape hatch, password hashing (Argon2), and a 20-year security record. LTS is supported until April 2028, with a clean upgrade to 6.2 LTS. |
| Frontend | **Server-rendered Django templates + HTMX + Alpine.js**, with one **TypeScript-free ES-module island** for the tree | The server decides what HTML exists, so private data never travels in JSON payloads the user can't see. That is the simplest way to meet spec §30 ("no hidden HTML / client payloads"). It's also good for accessibility, older devices and print. No Node build is needed. |
| Database | **PostgreSQL 17** | Recursive CTEs for bounded ancestry/descendant traversal; `pg_trgm` + full-text search for name search; JSONB for proposal payloads; strong transactions for the apply step; mature backup tools. |
| Graph | **No graph database** | The genealogy graph is sparse: about 2 parent edges per person, and a few unions. Depth-bounded recursive CTEs over indexed edge tables handle millions of rows fine. Cycle checks are a single ancestor query. A graph DB adds operational cost and buys nothing at this scale. |
| Auth | Django auth + **django-allauth** (email login, password reset, rate limiting) + custom invitation flow; optional TOTP for admins later | Established libraries, no external IdP, works offline. |
| Authorization | Small in-house **policy module** (`can(user, action, obj)` + visibility-scoped querysets) | The rules (living people, restricted grants, publication snapshots) are domain-specific. A generic library (django-guardian, django-rules) would add little. Keep it in one module and test it heavily. |
| File storage | Local filesystem through Django's `Storage` API; **S3-compatible** (django-storages) in production | Same code path. Files are never served from a public static path; every download goes through an authorizing view (`FileResponse` in dev, `X-Accel-Redirect` behind nginx in prod). |
| Images | **Pillow** (+ pillow-heif) | Thumbnails and derivatives with EXIF/GPS stripped. Originals are kept byte-for-byte. |
| Rich text | **Trix** editor → **nh3** (Rust ammonia) allow-list sanitizer on save | Simple toolbar for non-technical users, no build step, strict sanitizing. |
| Search | **PostgreSQL FTS + pg_trgm**, queried *through* the visibility-scoped querysets | Local, no extra service, and authorization applies before results, counts and snippets exist. Meilisearch/OpenSearch can come later if scale requires. |
| Tree visualization | **Layout computed in Python on the server**; browser renders SVG with **d3-zoom** (pan/zoom) only | One layout engine serves both the screen tree and the printed charts. The browser gets only the bounded, already-redacted subgraph it displays. |
| PDF | **WeasyPrint** (HTML/CSS Paged Media → PDF) | CSS `target-counter()` gives true page-number cross-references and **surname index page numbers**, plus running headers, US Letter and binding margins. This is the strongest single reason to choose Python. Charts are embedded as server-generated SVG. |
| Background jobs | **django-tasks** database backend (reference implementation of Django's new Tasks API) | Book generation and exports run outside requests. It uses Postgres as the queue: no Redis, nothing extra to run. |
| Email (local) | Custom email backend that **stores messages in the database** + an in-app **Dev Inbox** page | Invitation and reset links can be clicked inside the app. No Mailpit container needed, and the inbox is reachable from the dev toolbar. SMTP/SES/Postmark in production through Django's email backend setting. |
| Testing | **pytest + pytest-django**, **factory_boy**, **Hypothesis** (fuzzy dates and graph invariants), **pytest-playwright** (E2E, Python), **axe-core** via Playwright for a11y smoke checks, **pypdf** for PDF assertions | One language, one test runner. |
| Tooling | **uv** (Python + deps, lockfile), **ruff** (lint/format), **mypy** (domain modules), **Docker Compose** | Your WSL has Docker 26 but Python 3.8, so the app runs in a container with a pinned Python, and nothing global needs installing. |
| Production hosting (later) | Single VPS (Hetzner/DigitalOcean/Fly) running the same Compose stack behind Caddy/nginx; managed or self-run Postgres with nightly `pg_dump` + media sync to S3-compatible storage | About $10–25/month. No lock-in, and easy to hand over to a future maintainer. Decide at hardening time. |

### 2.2 Alternatives considered

| Option | Strengths | Why not first choice |
|---|---|---|
| **TypeScript: Next.js + Prisma/Drizzle + Auth.js + Postgres** | Best interactive-UI ecosystem, one language front-to-back, rich React tree libraries | Auth, roles, CSRF, admin and forms are mostly assembled by hand. RSC/route caching and client payloads are a real **privacy-leak risk** this spec singles out. Chromium PDF has no `target-counter`, so a surname index with page numbers needs Paged.js tricks. More moving parts for a solo maintainer. |
| **Ruby on Rails 8 + Hotwire** | Very close to Django in productivity; built-in auth generator, Active Storage, Solid Queue (DB-backed jobs) | Equivalent on most axes. Python wins on WeasyPrint and GEDCOM libraries, and on the larger pool of future maintainers. If you are much more fluent in Ruby, this is a fine swap. |
| **SPA (React/Vue) + JSON API (Django REST/FastAPI)** | Rich client UX | Doubles the surface where authorization must be right, puts more private data in client state, and slows delivery of a content-heavy, form-heavy app. |
| **SQLite instead of Postgres** | Zero services | Weaker FTS/trigram, single writer, and not what production will run. Docker is already available, so Postgres costs nothing extra locally. |
| **Neo4j / graph DB** | Native traversal | Not needed (see above). It would split transactions across two stores and complicate backups and exports. |

### 2.3 Main trade-offs of the recommendation

- **Interactivity ceiling:** HTMX plus a single tree island covers this app. If a future feature truly needs a SPA, for example a photo-tagging canvas, it can be another isolated island.
- **Python-side chart layout** means writing the pedigree/descendant layout ourselves, roughly 400–600 lines. That's a feature: the same code drives screen, print and continuation references.
- **WeasyPrint** needs Pango system libraries. The Docker image handles this.

---

## 3. Architecture Overview

```
                        ┌───────────────────────── Django process (one deployable) ─────────────────────────┐
Browser ── HTTPS ──►    │  public/   member/   editorial/   admin-area/      (URL areas + templates)        │
(HTML + HTMX,           │      │         │          │             │                                        │
 tree SVG island)       │      ▼         ▼          ▼             ▼                                        │
                        │  ┌──────────── Application services (use-cases, transactions) ───────────────┐   │
                        │  │ accounts │ genealogy │ evidence │ contributions │ scrapbook │ kitchen │   │   │
                        │  │ media │ publishing │ search │ printing │ archive │ audit │ moderation   │   │
                        │  └───────────────▲─────────────────────────────────────────────▲───────────┘   │
                        │      policy/ (authz + privacy + redaction — the ONLY place rules live)          │
                        └──────────────────┼─────────────────────────────────────────────┼───────────────┘
                                           │                                             │
                                  PostgreSQL (data + job queue + email outbox)     File storage (local → S3)
                                           ▲
                        Worker process (same codebase): PDF books, archive exports, thumbnails
```

Key rules:

1. **Views are thin.** They call services, and services call `policy`. No view or template decides visibility on its own.
2. **Every read of protected data goes through `Visible.for_user(user).<model>()`**, a scoped queryset factory. Unscoped default managers are banned outside services, and a test fails if a view imports one.
3. **One redaction function per entity type** (`present_person(person, viewer, purpose)`), used by profile pages, tree JSON, search snippets, PDFs and exports. "Consistency across surfaces" (spec §30) then holds by construction.
4. **Genealogy writes happen only in `contributions.apply()`** (plus seed/import). That gives one transactional path with integrity checks and audit.
5. **The public site reads only from `PublishedRevision` snapshots.** It never reads live private tables.
6. **Dev tools are a separate Django app that is not in `INSTALLED_APPS` or URLs unless `EVERYBRANCH_ENV=development`.** The production settings module refuses to start if it is present.

### 3.1 Repository structure

```
every-branch/
├── README.md                 quick start, accounts, commands
├── CLAUDE.md                 working agreement for AI-assisted sessions
├── Makefile                  up / seed / reset / test / e2e / lint
├── compose.yaml, Dockerfile, .env.example
├── pyproject.toml, uv.lock
├── manage.py
├── config/                   settings/{base,development,test,production}.py, urls.py, wsgi/asgi
├── everybranch/              one Django app per module (models · services · views · templates · tests)
│   ├── core/                 FuzzyDate, base models, sanitizer, UI components, design tokens
│   ├── policy/               capabilities, visibility querysets, living rules, redaction presenters
│   ├── accounts/             users, roles, access requests, invitations, account↔person links, email outbox
│   ├── genealogy/            Person, names, facts, relationships, places, graph queries, integrity, layout
│   ├── evidence/             sources, repositories, citations
│   ├── contributions/        change sets, review, apply, revert
│   ├── scrapbook/            memories, stories, comments, research questions, reports
│   ├── media/                upload validation, derivatives, secure serving, tagging
│   ├── kitchen/              recipes
│   ├── branches/             branch definitions and membership
│   ├── publishing/           articles, publication requests, published revisions, public site views
│   ├── search/               cross-entity search over scoped querysets
│   ├── printing/             charts (SVG), group sheets, registers, book jobs, print templates
│   ├── archive/              full export, GEDCOM export, manifest
│   ├── audit/                AuditEvent, history views
│   └── devtools/             dev toolbar, inbox, user switch, reset (dev/test only)
├── seed/                     dataset builders, standard/*.yaml narrative, asset generator, assets/
├── static/                   css/, js/tree/, vendor/ (htmx, alpine, trix, d3-zoom), fonts/
├── tests/e2e/                Playwright acceptance scenarios (§47), one file per scenario group
├── docs/                     SPEC, PROPOSAL, CHECKLIST, adr/, model + privacy + workflow + export docs
└── var/                      local media + generated books (git-ignored)
```

---

## 4. Domain Model

Identifiers: every user-facing entity has a **UUID primary key** (stable, non-enumerable, merge-safe) and an optional short human slug. Timestamps and `created_by` are on everything.

### 4.1 Fuzzy dates (value object, embedded as columns)

```
FuzzyDate: qualifier  (exact | about | before | after | between | estimated | unknown)
           precision  (day | month | year | decade)
           y, m, d            -- only to stated precision; NULLs otherwise (no fake Jan 1)
           y2, m2, d2         -- range end for "between"
           original_text      -- what the contributor typed ("abt 1928", "spring of '42")
           sort_lo, sort_hi   -- derived DATE bounds for sorting/filtering (never displayed)
```
`sort_lo`/`sort_hi` turn "1928" into [1928-01-01, 1928-12-31], so year filters and timeline ordering are correct while the display stays "1928". A tolerant parser accepts common genealogy forms (`abt`, `bef`, `aft`, `bet … and …`, `c.`, `ca.`) and GEDCOM date syntax.

### 4.2 Genealogy core

```
Person ─────────────── id, living_status (living|deceased|unknown), sex (female|male|unknown|other),
                        visibility, is_minor_override, created_by, row_version,
                        cached display fields (display_name, birth/death summary) ← recomputed on apply
  │
  ├─ PersonName ─────── type (birth|married|alias|nickname|religious|anglicized), given, middle,
  │                     surname, suffix, prefix, is_preferred, sort_key, date range, + Fact semantics*
  │
  ├─ Fact ───────────── subject (Person | Union), fact_type (birth, baptism, death, burial,
  │                     residence, occupation, military, immigration, education, custom…),
  │                     date: FuzzyDate, place → Place, value_text, description,
  │                     burial details (cemetery, section, plot, lat/lng) as typed JSON for burial,
  │                     confidence (verified|probable|unverified|disputed),
  │                     review_status (accepted|superseded|retracted),
  │                     is_preferred (≤1 preferred per subject+singular fact_type), notes, row_version
  │
  ├─ ParentChild ────── parent → Person, child → Person,
  │                     kind (biological|adoptive|step|foster|guardian|unknown),
  │                     confidence, review_status, date range (e.g. adoption), notes, visibility
  │
  └─ Union ──────────── partner_a, partner_b → Person (either may be NULL = unknown partner),
                        kind (marriage|civil_union|partnership|unknown),
                        status (ongoing|divorced|widowed|separated|annulled|ended),
                        confidence, review_status; marriage/divorce are Facts on the Union

Place ──────────────── name, hierarchy text ("Millbrook, Ashford County, Ohio, USA"), lat/lng?, notes
```

\* A name is a historical assertion like any other: it carries `confidence` and citations, so "her maiden name may have been Hale" is representable.

**Claims = Facts.** This is the key simplification. Spec §13 (life events) and §15 (claims) are one model. A person can have two `birth` Facts (1882 from a census, 1884 from a headstone), each with citations. A reviewer marks one `is_preferred` and sets confidence to `disputed`. The profile shows "Born 1882 (disputed — 1 other record)" with a link to the evidence. Single-valued fact types (birth, death, burial) allow many Facts but at most one preferred. Multi-valued types (residence, occupation) show all of them.

**Relationships are records, not derived rows.** Siblings, half-siblings, grandparents and cousins are **computed** from `ParentChild`: shared parents → full/half siblings, with the step/adoptive kind carried through. Step-parents can be explicit (`kind=step`) or inferred (parent's union partner), and the UI shows inferred ones as "stepfather (through marriage)".

**Integrity rules** (in `genealogy.integrity`, run in the apply transaction):
- Hard errors: self-parent; parent is already a descendant of the child (bounded recursive CTE, which also prevents cycles); duplicate equivalent edge (unique constraint on parent, child, kind); dangling references (FKs).
- Warnings, recorded but accepted: parent younger than 12 or older than 70 at birth; child born after the mother's death, or more than 1 year after the father's; more than 2 biological parents; life span over 110 years; marriage before age 14.

### 4.3 Evidence

```
Repository ─── name, address/URL (e.g. "Ashford County Courthouse")
Source ─────── title, source_type, author/issuer, created_date: FuzzyDate, url, repository,
               citation_text, record_identifier, accessed_on, transcription, notes,
               derivation (original | derivative | authored | testimony), visibility,
               media → MediaItem[] (scans)
Citation ───── source → Source, target (Fact | PersonName | ParentChild | Union | Person),
               detail ("p. 14, line 22"), stance (supports | contradicts | mentions),
               quality_note, created_by
```
A memory can be cited as evidence: `Source(type=personal_recollection, derivation=testimony)` linked to the `Memory`. That's how the spec's "reviewer may use a memory as evidence" works without memories ever editing the record.

### 4.4 Contributions and review

```
ChangeSet ───────── submitter, title, reason, status (draft|submitted|under_review|needs_info|
                    approved|partially_approved|rejected|withdrawn), assigned_reviewer?,
                    discussion → Comment[]
  └─ ProposedChange  op (create_person | add_name | add_fact | update_fact | retract_fact |
                         set_preferred | add_parent_child | add_union | update_union |
                         set_living_status | link_account_person | …),
                     target_type/target_id, base_row_version, payload (JSONB, validated by op schema),
                     attached citations/new sources/uploads,
                     status (pending|approved|rejected|stale), reviewer_note, applied_at
```
- **Partial approval:** each ProposedChange is decided on its own, and the ChangeSet status is derived from the item statuses.
- **Stale detection:** `base_row_version` is compared with the target's current `row_version` on review. If they differ, the item is marked stale and the reviewer sees a three-way view (original → proposed vs. current).
- **Apply** = one DB transaction per decision batch: integrity checks, write, bump versions, recompute cached display fields, write audit events.
- **Reversal** = a reviewer-created *compensating* ChangeSet ("Revert decision #123"), pre-filled with inverse ops. History is never rewritten.
- **Reviewer conveniences:** "approve as alternative claim" turns an `update_fact` into an `add_fact` (non-preferred). "Approve with confidence X" sets the confidence in the same step.

### 4.5 Scrapbook, media and kitchen

```
MediaItem ─────── kind (photo | document | recipe_card | audio_later), original file (immutable,
                  sha256), derivatives (thumb/display, EXIF-stripped), caption, date: FuzzyDate,
                  place, creator credit, context, tags, visibility, uploaded_by, moderation_state
  └─ MediaPersonTag  person?, label_text ("unknown man, left"), region (x,y,w,h %) optional,
                     status (suggested | confirmed), suggested_by
Memory/Story ──── kind (memory | story), title, body (sanitized HTML), author, period: FuzzyDate,
                  people[], branches[], media[], visibility, moderation_state
Recipe ───────── title, description, story, credited_person? / credited_text, contributor,
                  ingredients (ordered free-text lines + optional qty/unit), steps, times, yield,
                  categories, tags, card_scan → MediaItem, notes/variations, people[], branches[],
                  visibility
ResearchQuestion  title, description, people[], branches[], status, resolution_notes,
                  linked sources/changesets
Comment ─────────  generic target, author, body, edited_at, hidden_by/hidden_reason
Report ──────────  target, reporter, reason, status (open|resolved|dismissed), resolution
Branch ──────────  name, slug, description, cover media, summary,
                  definition (descendants_of | ancestors_of | curated), anchor person, depth,
                  curated members; computed membership cached in BranchMember (rebuilt on apply)
```

### 4.6 Publishing

```
Article ─────────── slug (permanent), title, summary, body, featured media, people/branches/places,
                    sources, related articles, categories/tags, author(s), status
PublicationRequest  target (Article | Recipe | MediaItem | Memory excerpt), requested_by,
                    proposed content snapshot, publisher decision + notes
PublishedRevision ─ target, revision_no, frozen JSON content (sanitized HTML, resolved names),
                    frozen public media derivatives (copied, EXIF-stripped), approved_by,
                    published_at, unpublished_at
```
The public site renders **only** `PublishedRevision`. An article that mentions a private living person stores the reference as the publisher approved it ("my grandmother"). It is never a live lookup, so editing the private record afterwards changes nothing publicly. Publishers see a diff against the previous published revision and a **privacy checklist** that is generated automatically: referenced people who are living or of unknown status, images tagged with living people, and exact dates.

### 4.7 Identity and access

```
User ──────────── email (login), display name, status (invited|active|suspended|deactivated),
                  roles (M2M: member | reviewer | publisher | admin), linked_person (via AccountPersonLink)
AccountPersonLink user, person, status (requested|approved|rejected), approved_by
AccessRequest ─── name, email, connection text, known relatives, status
                  (pending|needs_info|approved|declined), admin notes
Invitation ────── email, token_hash (SHA-256 of a 32-byte secret; raw token only in the email),
                  expires_at, status (active|accepted|expired|revoked), invited_by, access_request?,
                  roles to grant, person_to_link?
AccessGrant ───── (future-proofing, minimal now) user or role → restricted object
OutboundEmail ─── stored copy of every email (dev inbox; prod audit of sends, bodies redacted)
AuditEvent ────── actor, at, action, entity_type/id, before/after (JSON diff, secrets excluded),
                  reason, changeset?, request_id; append-only (DB trigger blocks UPDATE/DELETE)
BookJob ───────── requested_by, config JSON, privacy_mode, status, output file, edition label,
                  generated_at, people count; finished books retained as dated snapshots
```

---

## 5. Authorization and Privacy Model

> **Superseded in part by [ADR-0002](adr/0002-privacy-model.md)** (shared historical archive + stewarded family circles, three tiers of people: historical / living adult / living minor). Where §5.2–5.3 below conflict with ADR-0002, ADR-0002 wins.

### 5.1 Roles → capabilities (additive)

| Capability | Member | Reviewer | Publisher | Admin |
|---|:-:|:-:|:-:|:-:|
| Browse members-visibility content, tree, directory | ✓ | ✓ | ✓ | ✓* |
| Submit change sets, scrapbook items, comments | ✓ | ✓ | ✓ | ✓* |
| Review/apply genealogy changes, set preferred/confidence | | ✓ | | |
| View restricted genealogy records (for review) | | ✓ | | |
| Approve/unpublish public content | | | ✓ | |
| Access requests, invitations, users, roles, suspension | | | | ✓ |
| Moderate (hide comments/content, resolve reports) | | | | ✓ |
| Full archive export, view full audit | | | | ✓ |

\* Admin does **not** imply reviewer or publisher (spec §29). Seeded admins hold all four roles explicitly. A user can't review or publish their own submission unless they are the only person holding that role; this is a setting, defaulting to "allowed with a warning" for small families.

Suspended or deactivated users: their sessions are invalidated on status change, and the middleware rejects every authenticated request.

### 5.2 Visibility

Every protected object has `visibility ∈ {members, restricted}`. "Public" is **not** a visibility value. Public means "has a live PublishedRevision". This rule makes accidental exposure structurally impossible.

- **members**: any active user in the family scope.
- **restricted**: reviewers, admins, the uploader/author, the linked person themself, and explicit `AccessGrant`s.
- **Scope:** v1 has a single implicit family scope. Querysets filter through `policy.scope_for(user)`, so a `Circle` model can be added later without touching views.

### 5.3 Living-person rules (the "effective privacy" of a Person)

`effectively_living = living_status == living OR (unknown AND (no death fact AND (birth unknown OR born < 100 years ago)))`

For members viewing an effectively-living person (default policy, see question Q3):
- Shown: preferred name, relationships, profile photo if not restricted, birth **year only**.
- Hidden: exact birth date, birthplace detail, contact/address facts, restricted documents. Minors (under 18, or born in the last 18 years when uncertain) show first name + "living child" only, with no photos unless the item is explicitly marked members-visible by a parent or admin.
- Reviewers see full detail (they need it to review).

**Living people never appear on public pages** except as frozen text a publisher explicitly approved, and the publisher checklist flags them.

### 5.4 Enforcement points (tested individually)

Profile pages · tree JSON · directory and global search (results, counts, autocomplete, snippets) · file download view · dashboard activity · notifications/emails · print jobs (privacy mode is checked against the requester's rights *at generation time*) · archive exports (admin only; a "deceased-only/public" export mode is available to members) · public site (snapshots only) · HTTP caching (`Cache-Control: private, no-store` on all authenticated responses; public pages cacheable).

---

## 6. Local Development Environment

```bash
git clone … && cd every-branch
cp .env.example .env          # optional; defaults work
make up                       # docker compose up --build: db, web (runserver), worker
make seed                     # migrate + load "standard" dataset + seeded accounts
open http://localhost:8000    # dev toolbar at bottom: switch user, inbox, reset
make test                     # unit + integration (pytest, isolated test DB)
make e2e                      # Playwright against a fresh "minimal" dataset
make reset DATASET=standard   # drop & reseed (refuses unless EVERYBRANCH_ENV=development)
```

- **Compose services:** `db` (postgres:17, named volume → persists across restarts), `web` (Django runserver, source bind-mounted for hot reload), `worker` (task runner). Media lives in a bind-mounted `./var/media` so you can inspect files directly.
- The image installs Python 3.12 via uv, WeasyPrint system libraries, and self-hosted fonts. **No internet is needed at runtime**: fonts, JS (htmx, alpine, d3-zoom, trix) and CSS are vendored under `static/vendor/`.
- Config via env vars (`django-environ`): `EVERYBRANCH_ENV=development|test|production`, `DATABASE_URL`, `SECRET_KEY`, `MEDIA_ROOT`, `EMAIL_BACKEND`, `INVITATION_TTL_DAYS`.
- **Seeded credentials cannot work in production:** seeded users get a password hash flagged `dev_seed=True`, and the production settings refuse login for those accounts. On top of that, the seed command is unavailable outside development/test.
- **Dev toolbar** (dev-only app): switch to any seeded user (a real login via a dev-only backend, logged as such), go anonymous, open the inbox, list invitations with clickable links, reset the dataset, show the current user's roles/scope. The real sign-in page is untouched and E2E tests use it.

Note: Ubuntu 20.04 in your WSL reached end of standard support in 2025. Docker isolates us from it, but upgrading the distro at some point is worthwhile.

---

## 7. Demonstration Data and Testing Strategy

### 7.1 Datasets

| Profile | How built | Use |
|---|---|---|
| `empty` | migrations + admin only | onboarding |
| `minimal` (~15 people) | Hand-written Python fixtures covering every edge case once | **All automated tests** |
| `standard` (~160 people, 7 generations, 8+ branches) | **Hand-authored narrative YAML** (`seed/standard/*.yaml`: people, events, stories, recipes, sources) + a deterministic builder | Demos, manual testing |
| `large` (5k) / `stress` (50k) | Procedural generator, fixed RNG seed, realistic distributions | Iteration 7 performance |

**Standard dataset sketch (all fictional):** families anchored in invented places ("Ashford County", "Millbrook", "Cedar Hollow"). Surnames such as Whitlow, Okafor, Brennan, Lindqvist, Delacroix-Ruiz, Hale, Marchetti and Thorne. The branches join through marriages across generations, including one spouse who brings a whole ancestral branch. Deliberate edge cases from spec §40 are placed in the story: a second-cousin marriage in the 1890s (pedigree collapse), a widower's remarriage with half-siblings, a 1950s adoption, a 1970s divorce and blended family, a "John Hale" and a "John Hale" in the same county, a likely duplicate "Margaret Brennan" / "Maggie Brennan", a disputed 1882/1884 birth, a foundling with unknown parents, a disconnected research cluster, a family of 13 children, living adults, living minors, and unknown-status cousins.

**Demo media is generated, not downloaded** (see Q4): a seed script builds clearly watermarked "FICTIONAL DEMO" sepia portrait placeholders, documents typeset with WeasyPrint/Pillow (census pages, obituary clippings, a marriage license, Family Bible pages), and handwritten-style recipe cards in a bundled OFL script font. Everything is deterministic and checked into `seed/assets/` or regenerated by `make seed-assets`.

**Seeded workflow states:** every state listed in spec §43 is present, including about 20 pending change sets (some stale, some invalid-cycle proposals, one needs-info), publication requests, open reports, and two previously generated books.

### 7.2 Tests (priority order)

1. **Policy/privacy matrix tests:** a table-driven test that runs every (role × object visibility × living status × surface) combination against every enforcement point. This is the most valuable test in the codebase.
2. **Genealogy integrity:** cycle rejection, duplicate edges, sibling/half/step derivation, pedigree collapse traversal termination, plus Hypothesis-generated random graphs checking invariants.
3. **FuzzyDate** parsing, display round-trip and sort bounds (property tests).
4. **Contribution apply:** partial approval, stale detection, transactional rollback on integrity failure, audit rows written, reversal.
5. **Publishing isolation:** editing the source after publishing doesn't change the public page; unpublish returns 404 and blocks media.
6. **File access:** direct media URLs return 404/403 without rights; path traversal attempts; EXIF stripped from served derivatives.
7. **PDF:** book generation for the minimal dataset; assert via pypdf that index page numbers point to pages that contain the name, that restricted names are absent, and that charts don't exceed page bounds.
8. **E2E (Playwright):** every acceptance scenario in spec §47 is a test file, run against real login. axe-core checks on key pages.
9. Migration test (migrate from zero and back) and seed validation (the standard dataset passes the integrity checker with zero errors).

---

## 8. Prioritized Roadmap (vertical slices, each one runnable)

The spec's ordering is mostly kept. Two changes: **basic sign-in moves into iteration 0** (everything depends on it), and **the full invitation flow moves earlier** than the public site, because it is the first thing a real family member touches.

| # | Slice | Done when |
|---|---|---|
| **0** | **Foundation:** repo, Compose, settings, design system (tokens, type, layout shell for public/member/editorial), User + roles, login/logout/reset via the DB email inbox, policy module skeleton, audit log, dev toolbar, `minimal` seed, pytest + Playwright running in CI-like `make` targets | Seeded users can sign in and out, see role-appropriate empty nav, and tests pass |
| **1** | **Genealogy archive (read):** Person/Name/Fact/ParentChild/Union/Place/Source/Citation, FuzzyDate, profile page + timeline + evidence drawer, directory with search/filter, derived relationships, living-person redaction, tree (ancestors/descendants/family, depth, focal switch, pan/zoom, dashed uncertain edges, accessible list view), `standard` genealogy seed | Spec §47 "Family Tree" scenarios 1–7 pass |
| **2** | **Genealogy collaboration:** "Add a relative / Suggest a correction / Add a source / Suggest a relationship" forms, ChangeSet review queue with diff, needs-info loop, partial approval, preferred/alternative claims, confidence, stale detection, integrity errors/warnings, reversal, audit UI | "Genealogy Collaboration" and "Conflicting Evidence" 1–5 pass, and §47 tree scenario 8 |
| **3** | **Family scrapbook:** media upload pipeline (validation, originals, derivatives, EXIF strip, secure serving), album, person tagging (incl. unidentified), memories/stories, recipes + print CSS, comments, reports/moderation, research questions, member dashboard | "Family Contributions" 1–6 pass |
| **4** | **Membership & administration:** access requests → invitations → accept → account, resend/revoke/expire, suspension, role management, account-person linking flow, admin audit viewer | "Registration and Invitations" passes, plus authz scenarios 1–5 |
| **5** | **Public website & publishing:** homepage, articles, public recipes/photos, publication requests, snapshots, publisher privacy checklist, unpublish, OpenGraph metadata, sitemap, public search | "Public Browsing", Contributions 7–8, and remaining authz scenarios pass |
| **6** | **Printing & preservation:** pedigree chart (4 gens/page + continuation), descendant chart with page splits, family group sheets, register report, book generator (sections, privacy modes, TOC, surname index, editions), full archive export (ZIP: JSON-Lines per entity + JSON Schema + manifest + originals + README), GEDCOM 5.5.1 export, backup/restore docs | "Printing and Preservation" passes |
| **7** | **Hardening:** a11y audit, security review (headers/CSP, rate limits, upload fuzzing), `large`/`stress` datasets + query budgets, error pages, deployment guide, production settings check | Deployment checklist complete |
| Later | Relationship calculator, GEDCOM import, merge workflow, tiled poster, cookbook PDF, oral histories, maps, anniversaries, newsletter, memory prompts, multi-circle scopes | separately prioritized |

The rough size is weeks of focused work per slice for slices 1, 2 and 6, and less for the others. Slices 1 and 2 carry the most design risk and should get your closest review.

---

## 9. Risks and Where the Spec May Be Over-Complicated

**Risks**

1. **Privacy leaks through a "side door"** (search snippet, tree JSON, PDF, thumbnail URL, email notification). *Mitigation:* single policy and redaction module, the "public = snapshot" rule, and the matrix test across all surfaces.
2. **The claims model making simple things hard.** *Mitigation:* claims exist only for genealogy facts. Every member-facing form collects plain answers ("When was she born?"), and the system creates Facts and Citations behind the scenes. Evidence UI is a drawer, not a page you must go through.
3. **Book generator scope.** It is effectively a desktop-publishing feature. *Mitigation:* build it from parts that ship earlier (charts, group sheets, register). The first book version has fixed section ordering and one theme.
4. **Chart pagination** (pedigree collapse, wide descendant generations). *Mitigation:* use standard genealogical chart conventions: fixed generations per page, "continued on p. N" references, and a reference number for a repeated ancestor instead of redrawing them.
5. **Seed data effort.** A coherent 160-person, 7-generation story with sources and media is a real writing task. *Mitigation:* author it in YAML incrementally per slice. The minimal dataset unblocks tests early.
6. **Solo maintainer / bus factor.** *Mitigation:* boring stack, docs-in-repo, the archive export format documented as if for a stranger.

**Potential over-complication (recommend simplifying for v1)**

- **Restricted visibility with per-user grants:** keep `AccessGrant` in the schema but have no grant-management UI in v1 (restricted = reviewers, admins, the owner and the subject).
- **Generic "publish anything" (photos, memory excerpts):** v1 publishes Articles, Recipes and Photos. Memory excerpts get published by quoting them in an Article.
- **Merge workflow, tiled posters, GEDCOM import:** defer, as the spec itself suggests. Keep duplicate *warnings* in slice 2.
- **Stress dataset (50k):** generate it in slice 7 only; schema and indexes are designed for it from day one.
- **Separate review states "submitted" vs "under review":** keep both. They're cheap, and "under review" (a reviewer claimed it) helps avoid double work.

**Gaps and ambiguities I resolved with defaults (tell me if any are wrong)**

- **Sex/gender is not mentioned in the spec**, but pedigree charts, GEDCOM and "mother/father" wording need it. Default: optional `sex` (female/male/unknown/other-as-recorded). The UI uses "parent" wording when unknown. Gender identity can be a separate optional field later.
- **"Living" inference:** unknown-status people born less than 100 years ago, or with no dates, are treated as living.
- **Self-review:** allowed with a visible warning when the reviewer is the submitter (small families may have one historian).
- **Who may edit scrapbook items:** the author and admins. Others comment.
- **Account ↔ person linking:** the member requests it in Account Settings or during invite acceptance (the invite can pre-link it), and an admin approves.
- **Notifications:** in-app on the dashboard and "My Contributions", plus email only for invitations, password reset and "your contribution needs information". No digest emails in v1.
- **Rich text in articles/stories:** Trix with headings, bold/italic, lists, links, quotes and inline images from the album. No raw HTML.

---

## 10. Open Questions (answers change architecture)

**Answered 2026-11-29:** 1 → Django accepted ([ADR-0001](adr/0001-technology-stack.md)). 2 → Docker accepted. 3 → see [ADR-0002](adr/0002-privacy-model.md) (proposed; awaiting confirmation). 4 → yes, public life pages for deceased ancestors ([ADR-0003](adr/0003-public-person-pages.md)). 5 → synthetic media ([ADR-0004](adr/0004-synthetic-demo-media.md)).

Original questions, kept for the record:

1. **Stack fluency.** The recommendation is Python/Django + HTMX. Are you comfortable owning a Python codebase long-term, or would you rather I re-plan around TypeScript (Next.js) or Rails? This is the one decision that's expensive to reverse.
2. **Docker as the standard way to run it.** You have Docker 26 in WSL. Is "`make up` runs everything in Compose" acceptable, or do you need it to also run natively without Docker?
3. **What do ordinary members see about living relatives?** Proposed default: name, relationships and birth year (no exact dates, places, contact or address details). Living minors show first name only. Reviewers see everything. Is that the right balance for your family, or should members see full details of living adults?
4. **Public person pages.** Should deceased ancestors be able to have their own *public* life pages (via the publishing workflow), or is the public site limited to articles, recipes and photos in v1? (Proposed: articles/recipes/photos only; articles cover individual ancestors.)
5. **Demo imagery.** Proposed: fully synthetic, watermarked images and documents generated by script. The alternative is public-domain archival photographs, which are more evocative but depict real people under fictional names. OK to go synthetic?
