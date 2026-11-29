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
- [ ] FuzzyDate value object + parser + sort bounds
- [ ] Person, PersonName, Fact, ParentChild, Union, Place
- [ ] Source, Repository, Citation
- [ ] Derived relationships (siblings, half, step, grandparents)
- [ ] Living-person rules + person presenter/redaction
- [ ] Person profile + timeline + evidence drawer
- [ ] People directory + filters + name search (trigram)
- [ ] Bounded graph queries + server-side tree layout
- [ ] Tree UI (ancestors/descendants/family, depth, focal switch, zoom/pan, uncertain edges) + list alternative
- [ ] Branch definitions + membership + branch pages
- [ ] `standard` dataset: genealogy portion

## Slice 2 — Genealogy collaboration
- [ ] ChangeSet / ProposedChange + op schemas
- [ ] Contribution forms (add relative, correction, source, relationship)
- [ ] Integrity checks (errors vs warnings) + duplicate warnings
- [ ] Review queue, diff view, needs-info loop, partial approval
- [ ] Preferred/alternative claims, confidence setting
- [ ] Stale detection, transactional apply, revert
- [ ] My Contributions, audit history views
- [ ] Seeded change sets in all states

## Slice 3 — Family scrapbook
- [ ] Media upload pipeline (validation, originals, derivatives, EXIF strip, protected serving)
- [ ] Family Album + person tagging (incl. unidentified)
- [ ] Memories & stories, recipes (+ print layout), research questions
- [ ] Comments, reports, moderation
- [ ] Member dashboard
- [ ] Synthetic demo asset generator + scrapbook seed content

## Slice 4 — Membership & administration
- [ ] Access requests, invitations (issue/resend/revoke/expire/accept)
- [ ] Member management, roles, suspension, account↔person linking
- [ ] Admin audit viewer, application settings

## Slice 5 — Public website & publishing
- [ ] Articles + revisions
- [ ] Publication requests, published snapshots, publisher checklist, unpublish
- [ ] Public homepage, stories, kitchen, about, metadata/OG, sitemap
- [ ] Public search

## Slice 6 — Printing & preservation
- [ ] Pedigree chart PDF with continuations
- [ ] Descendant chart PDF with page splits
- [ ] Family group sheets, register report
- [ ] Book generator (sections, privacy modes, TOC, surname index, editions)
- [ ] Full archive export (manifest, JSONL, originals) + docs
- [ ] GEDCOM 5.5.1 export
- [ ] Backup & restore docs (tested)

## Slice 7 — Hardening
- [ ] Accessibility audit (WCAG 2.2 AA targets)
- [ ] Security review: headers/CSP, rate limits, upload fuzzing, authz matrix complete
- [ ] `large` / `stress` datasets + performance budgets
- [ ] Production deployment guide

## Backlog (deferred, intentionally)
- [-] Relationship calculator
- [-] GEDCOM import
- [-] Duplicate merge workflow
- [-] Tiled poster charts
- [-] Cookbook generator
- [-] Oral histories (audio/video)
- [-] Historical maps, anniversaries, newsletter, memory prompts
- [-] Multi-circle privacy scopes, per-user access-grant UI
- [-] Admin TOTP / 2FA
