# EveryBranch

*Every branch belongs. Every life has a story.*

EveryBranch is a collaborative family history, genealogy and preservation platform: a living family book that everyone contributes to.

**Status:** slices 0–2 are built: sign-in, roles, audit history, local email and dev tools; the genealogy archive (life pages with evidence, people directory, interactive family tree, branches, family circles and privacy); and genealogy contributions with review (Add to Our Book, review queue, questions and replies, partial approval, reversible approvals). The family scrapbook (photos, memories, recipes) comes next. See [docs/CHECKLIST.md](docs/CHECKLIST.md).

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

`applicant@` (pending access request) and `invited@` (pending invitation) arrive with slice 4, when access requests and invitations are built.

## Commands

| Command | What it does |
|---|---|
| `make up` / `make down` | Start / stop the stack |
| `make logs` | Follow web logs |
| `make seed DATASET=minimal` | Load a dataset into an empty database (`empty`, `minimal`) |
| `make reset DATASET=minimal` | **Erase everything** and reload a dataset |
| `make test` | Unit + integration tests (pytest, isolated test database) |
| `make e2e` | Browser tests with Playwright (headless Chromium) |
| `make lint` / `make fmt` | Ruff checks / auto-fix |
| `make migrate` | Apply new migrations (run after pulling changes; `make up` also does this) |
| `make migrations` | Create new migrations |
| `make lock` | Re-lock dependencies after editing `pyproject.toml` |
| `make shell` / `make psql` | Django shell / database shell |

For a real deployment, create the first administrator with `python manage.py create_admin you@example.com --name "Your Name"`.

## Documentation

- Product specification: [docs/SPEC.md](docs/SPEC.md)
- Architecture proposal and roadmap: [docs/PROPOSAL.md](docs/PROPOSAL.md)
- Decisions: [docs/adr/](docs/adr/)
- Implementation checklist: [docs/CHECKLIST.md](docs/CHECKLIST.md)
