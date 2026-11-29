# ADR-0001: Technology stack

- Status: **Accepted** (owner approval 2026-11-29)
- Context: `docs/PROPOSAL.md` §2

## Decision

A Django modular monolith, server-rendered, on PostgreSQL, run through Docker Compose.

| Concern | Choice |
|---|---|
| Language / framework | Python 3.12, Django 5.2 LTS |
| UI | Django templates; HTMX + Alpine.js where interactivity helps; one ES-module island for the tree |
| Database | PostgreSQL 17 (recursive CTEs, FTS, pg_trgm, JSONB) |
| Auth | Django built-in auth with an email-as-username custom user, Argon2 hashing, **django-axes** for login rate limiting/lockout, custom invitation flow |
| Files | Django Storage API → local filesystem (dev), S3-compatible (prod); served only through authorizing views |
| PDF | WeasyPrint |
| Jobs | Postgres-backed task queue (added when the first background job lands) |
| Email | DB-stored outbound email + dev inbox (dev/test); SMTP-compatible backend in production |
| Tests | pytest, pytest-django, factory_boy, Hypothesis, pytest-playwright |
| Tooling | uv (lockfile), ruff, Docker Compose (v2 preferred; file kept compatible with legacy `docker-compose` 1.25) |

## Changes from the proposal

- **django-allauth dropped in favour of Django's built-in auth views + django-axes.** Membership is invitation-only and there's no social login, so allauth's main value (signup flows, social providers) doesn't apply. Built-in views give login, logout and password reset with less configuration. If open registration or SSO arrives later, allauth can be added.
- **Django admin is not installed.** It would be a second, unaudited write path around the review workflow. All administration happens in purpose-built, audited screens.

## Consequences

- One language end to end. PDF cross-references and indexes come from CSS Paged Media.
- A small amount of JS. If a future feature needs rich client state, it becomes an isolated island.
- The owner's WSL has Python 3.8 and legacy Compose. Docker isolates the runtime, but upgrading to Compose v2 (`docker-compose-v2` / `docker-compose-plugin`) is recommended.
