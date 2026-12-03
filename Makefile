# EveryBranch developer commands. Run `make help` for a list.
COMPOSE ?= $(shell docker compose version >/dev/null 2>&1 && echo "docker compose" || echo "docker-compose")
RUN     := $(COMPOSE) run --rm web
DATASET ?= standard
ARGS    ?=
# Run a command in the dev container against the database in .env.local (Neon), not the local one.
NEON    := $(RUN) sh -c 'set -a && . ./.env.local && set +a && exec "$$@"' neon
# The same, over Neon's direct (unpooled) connection: needed for migrations and other admin work.
NEON_DIRECT := $(RUN) sh -c 'set -a && . ./.env.local && set +a && export DATABASE_URL="$$DATABASE_URL_UNPOOLED" && exec "$$@"' neon

.PHONY: help build up down logs seed reset test test-changed test-impact test-file test-fast test-fresh e2e lint fmt lock migrate migrations shell psql neon-check neon-migrate neon-admin r2-check redis-check email-check

help: ## Show available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

build: ## Build the development image
	$(COMPOSE) build web

up: ## Start database, web app and print/export worker (http://localhost:8000)
	$(COMPOSE) up -d --build web worker
	@echo "EveryBranch is starting at http://localhost:8000 (logs: make logs)"

down: ## Stop all containers (data is kept)
	$(COMPOSE) down

logs: ## Follow web app logs
	$(COMPOSE) logs -f web

seed: ## Load a demo dataset into an empty database (DATASET=empty|minimal|standard)
	$(RUN) sh -c "python manage.py migrate --noinput && python manage.py seed --dataset $(DATASET)"

reset: ## DESTRUCTIVE: wipe all data and reload a demo dataset (DATASET=empty|minimal|standard|large|stress)
	$(RUN) sh -c "python manage.py migrate --noinput && python manage.py seed --dataset $(DATASET) --reset --yes"

WORKERS ?= auto

# Speed: each test worker keeps its database between runs (no rebuilding, migrating and seeding
# every time, ~30-40s). It is rebuilt automatically when migrations or the demo data change;
# `make test-fresh` forces it.
TESTDB_HASH = $(shell cat $$(find everybranch -path '*/migrations/*.py' | sort) $$(find seed everybranch/devtools -name '*.py' -not -path '*/tests/*' | sort) 2>/dev/null | sha1sum | cut -c1-12)
TESTDB_FLAGS = $(shell mkdir -p var; if [ "$$(cat var/.testdb-hash 2>/dev/null)" = "$(TESTDB_HASH)" ]; then echo --reuse-db; else echo "$(TESTDB_HASH)" > var/.testdb-hash; echo "--reuse-db --create-db"; fi)

test: ## Run all unit and integration tests in parallel (ARGS="-k name" to filter, WORKERS=1 for serial)
	$(RUN) pytest $(TESTDB_FLAGS) -n $(WORKERS) $(ARGS)

SCOPE ?=

test-changed: ## Test what the change reaches: level 0 (focused) to 6 (full), gauged or SCOPE=0-6
	@args="$$(SCOPE=$(SCOPE) python3 tools/test_impact.py)"; \
	if [ -z "$$args" ]; then echo "Nothing to test for these changes."; exit 0; fi; \
	$(RUN) pytest $(TESTDB_FLAGS) $$args $(ARGS)

test-impact: ## Show how far the current change reaches and which tests it would run (runs nothing)
	@SCOPE=$(SCOPE) python3 tools/test_impact.py --explain >/dev/null

test-file: ## Quick: one file or test, no parallel start-up (T=path/to/test_x.py or T=path::test_name)
	$(RUN) pytest $(TESTDB_FLAGS) -p no:xdist $(T) $(ARGS)

test-fast: ## Everything except the slow performance budgets
	$(RUN) pytest $(TESTDB_FLAGS) -n $(WORKERS) -m "not e2e and not slow" $(ARGS)

test-fresh: ## Full suite with freshly built test databases
	$(RUN) pytest --create-db -n $(WORKERS) $(ARGS)

e2e: ## Run browser end-to-end tests with Playwright (ARGS="-k tree" to filter)
	$(COMPOSE) build e2e
	$(COMPOSE) run --rm e2e pytest -m e2e tests/e2e $(ARGS)

lint: ## Check lint and formatting
	$(RUN) sh -c "ruff check . && ruff format --check ."

fmt: ## Auto-fix lint and formatting
	$(RUN) sh -c "ruff check --fix . && ruff format ."

lock: ## Regenerate uv.lock after editing pyproject.toml
	docker run --rm -u $$(id -u):$$(id -g) -e HOME=/tmp -e UV_CACHE_DIR=/tmp/uv \
		-v "$(CURDIR)":/app -w /app python:3.12-slim-bookworm \
		sh -c "pip install -q --user uv==0.5.11 && /tmp/.local/bin/uv lock"

requirements: ## Export requirements.txt for Vercel from uv.lock (production deps only)
	docker run --rm -u $$(id -u):$$(id -g) -e HOME=/tmp -e UV_CACHE_DIR=/tmp/uv \
		-v "$(CURDIR)":/app -w /app python:3.12-slim-bookworm \
		sh -c "pip install -q --user uv==0.5.11 && /tmp/.local/bin/uv export --no-dev --no-hashes --format requirements-txt -o requirements.txt"

migrate: ## Apply database migrations (run after pulling new code)
	$(RUN) python manage.py migrate

migrations: ## Create new database migrations
	$(RUN) python manage.py makemigrations

shell: ## Django shell
	$(RUN) python manage.py shell

psql: ## Database shell
	$(COMPOSE) exec db psql -U everybranch everybranch

neon-check: ## Neon: test the pooled (website) and direct (worker) connections in .env.local
	$(NEON) python manage.py check_database
	$(NEON_DIRECT) python manage.py check_database

neon-migrate: ## Neon: apply migrations to the database in .env.local
	$(NEON_DIRECT) python manage.py migrate --noinput

neon-admin: ## Neon: create the first administrator (EMAIL=... NAME="..."; asks for a password)
	$(NEON_DIRECT) python manage.py create_admin "$(EMAIL)" --name "$(NAME)"

r2-check: ## Storage: write/read/delete a test file in the STORAGE_* bucket from .env.local; confirm it's private
	$(NEON) python manage.py check_storage

redis-check: ## Cache: set/count/read/delete a test key in the REDIS_URL from .env.local
	$(NEON) python manage.py check_cache

email-check: ## Email: send one real test email via the EMAIL_* settings in .env.local (TO=you@example.com)
	$(NEON) python manage.py check_email --to "$(TO)"
