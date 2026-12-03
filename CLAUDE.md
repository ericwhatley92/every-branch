# EveryBranch — working notes for AI-assisted sessions

Read these first, in order:
1. `docs/SPEC.md` — product vision and requirements (owner-authored; do not edit without asking).
2. `docs/PROPOSAL.md` — agreed architecture, domain model, privacy model, roadmap.
3. `docs/CHECKLIST.md` — what is done, in progress, deferred. Update it as work lands.
4. `docs/adr/` — recorded decisions and their rationale.

Status: slices 0–8 done (see docs/CHECKLIST.md; manual a11y pass and external pen test still open). Docs: contribution-workflow, scrapbook, membership, publishing, deployment, backup-and-restore, security, accessibility (all in docs/). In-app help guides live in everybranch/handbook/guides/ — update them when features change.

Shell note: when running commands through `wsl ... bash -lc '...'`, never put backticks or apostrophes inside the quoted command; write commit messages to a file and use `git commit -F`.

Testing loop: use `make test-file T=...` while iterating and `make test-changed` (levels 0-6 gauged from a dependency map; `make test-impact` explains; `SCOPE=` overrides) before pushing. Run the full `make test` only when the gauge reaches level 6 or before risky pushes, and `make e2e ARGS="-k ..."` only for the areas whose templates or JS changed.

Non-negotiables (from the spec):
- Privacy rules live only in the policy module; every surface (pages, tree, search, files, PDFs, exports, emails) goes through it.
- The public site renders only published snapshots, never live private records.
- Genealogy changes go through review; approval status, confidence and visibility are separate fields.
- Don't fabricate precision in dates (no default Jan 1).
- No placeholder features presented as done. Mark `[x]` in the checklist only when verified by tests.
- Demo data is fictional and labeled as such. Never use real family information.
- Run tests after changes and report actual results.

Environment: repo lives in WSL (Ubuntu 20.04, system Python 3.8). Run the app through Docker Compose, not system Python.
