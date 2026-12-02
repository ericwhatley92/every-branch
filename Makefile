# EveryBranch developer commands. Run `make help` for a list.
COMPOSE ?= $(shell docker compose version >/dev/null 2>&1 && echo "docker compose" || echo "docker-compose")
RUN     := $(COMPOSE) run --rm web
DATASET ?= standard
ARGS    ?=
# Run a command in the dev container against the database in .env.local (Neon), not the local one.
NEON    := $(RUN) sh -c 'set -a && . ./.env.local && set +a && exec "$$@"' neon
# The same, over Neon's direct (unpooled) connection: needed for migrations and other admin work.
NEON_DIRECT := $(RUN) sh -c 'set -a && . ./.env.local && set +a && export DATABASE_URL="$$DATABASE_URL_UNPOOLED" && exec "$$@"' neon

.PHONY: help build up down logs seed reset test e2e lint fmt lock migrate migrations shell psql neon-check neon-migrate neon-admin r2-check redis-check email-check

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

test: ## Run unit and integration tests in parallel (ARGS="-k name" to filter, WORKERS=1 for serial)
	$(RUN) pytest -n $(WORKERS) $(ARGS)

test-fast: ## Everything except the slow performance budgets
	$(RUN) pytest -n $(WORKERS) -m "not e2e and not slow" $(ARGS)

e2e: ## Run browser end-to-end tests with Playwright
	$(COMPOSE) build e2e
	$(COMPOSE) run --rm e2e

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
