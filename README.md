# EveryBranch

*Every branch belongs. Every life has a story.*

EveryBranch is a collaborative family history, genealogy and preservation platform: a living family book that everyone contributes to.

**Status:** slices 0–6 are built: accounts and roles, the genealogy archive with circle-based privacy, contributions and review, the family scrapbook, membership and administration, the public website and publishing, and printing & preservation (charts, family books, archive and GEDCOM exports, via a background worker). Deployment: [docs/deployment.md](docs/deployment.md). See [docs/CHECKLIST.md](docs/CHECKLIST.md).

## Quick start

Requirements: Docker with Compose (v2 `docker compose`, or legacy `docker-compose` ≥ 1.25) and `make`.

```bash
make up      # build and start Postgres + the web app in the background
make seed    # load the demo accounts (first run only)
```

Open **http://localhost:8000**. In development a dark toolbar at the bottom lets you switch between demo accounts, open the local email inbox, and reach the dev tools page (`/__dev__/`).

Data lives in a Docker volume and survives `make down` / `make up`.

## Demo accounts (development only)

Every account uses the password **`EveryBranch-demo!`**. All are fictional. Seeded accounts are flagged and **refused at sign-in in production**.

| Email | Name | Roles / status |
|---|---|---|
| admin@example.test | Rowan Whitlow | Admin, Reviewer, Publisher, Member |
| historian@example.test | Eleanor Brennan | Reviewer, Member |
| editor@example.test | Theo Marchetti | Publisher, Member |
| contributor@example.test | Priya Lindqvist | Member |
| relative@example.test | Casey Hale | Member |
| adminonly@example.test | Jordan Okafor | Admin, Member (no editorial roles) |
| cousin@example.test | Ngozi Okafor | Member of the Okafor circle only (privacy testing) |
| suspended@example.test | Morgan Thorne | Member, **suspended** |

| pending@example.test | Jamie Lindqvist | Invited by a member; **awaiting approval** (can't sign in yet) |

Also seeded: `applicant@example.test` is a pending **access request** (no account yet; see Editor's Desk → Access Requests), and `invited@example.test` has an **active invitation**. Open the dev inbox (`/__dev__/inbox/`) and follow the link to try joining.

## Commands

| Command | What it does |
|---|---|
| `make up` / `make down` | Start / stop the stack (database, web app, print/export worker) |
| `make logs` | Follow web logs |
| `make seed DATASET=minimal` | Load a dataset into an empty database (`empty`, `minimal`) |
| `make reset DATASET=minimal` | **Erase everything** and reload a dataset |
| `make test-file T=path` | One test file (or `path::test_name`), no parallel start-up: a few seconds |
| `make test-changed` | Tests for what the change reaches, at a level gauged from the change: 0 focused (changed tests only), 1 direct, 2 near, 3 neighbourhood, 4 wide (steps out through the dependency map), 5 broad, 6 full. Force with `SCOPE=0`-`6` or a level name |
| `make test-impact` | Show the level, why, and which tests it would run, without running them |
| `make test` | All unit + integration tests, in parallel (~1.5 minutes). Run before pushing. `WORKERS=1` for serial; `ARGS="-k tree"` filters |
| `make test-fast` | The same, without the slower performance-budget tests |
| `make test-fresh` | The full suite with freshly built test databases |
| `make e2e` | Browser tests with Playwright (headless Chromium); `ARGS="-k tree"` runs some |
| `make lint` / `make fmt` | Ruff checks / auto-fix |
| `make migrate` | Apply new migrations (run after pulling changes; `make up` also does this) |
| `make migrations` | Create new migrations |
| `make lock` | Re-lock dependencies after editing `pyproject.toml` |
| `make shell` / `make psql` | Django shell / database shell |

Test databases are kept between runs (`--reuse-db`), which saves about 30-40 seconds a run. They
are rebuilt automatically when a migration or the demo data changes; `make test-fresh` or
deleting `var/` forces it.

For a real deployment, create the first administrator with `python manage.py create_admin you@example.com --name "Your Name"`.

## Documentation

- Product specification: [docs/SPEC.md](docs/SPEC.md)
- Architecture proposal and roadmap: [docs/PROPOSAL.md](docs/PROPOSAL.md)
- Decisions: [docs/adr/](docs/adr/)
- Implementation checklist: [docs/CHECKLIST.md](docs/CHECKLIST.md)

## License

Copyright (c) 2026 Eric Whatley. All rights reserved. The source is published to be viewed,
not reused: see [LICENSE](LICENSE). Copying, modifying, deploying or reusing any part of it
needs the author's written permission.
