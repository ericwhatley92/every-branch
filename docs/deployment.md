# Deploying EveryBranch (Vercel + a PDF worker)

This guide connects every service EveryBranch needs in production. The website runs on **Vercel**. Book/chart PDFs and archive exports run in a small **worker** on a container host, because WeasyPrint needs system libraries Vercel's Python runtime doesn't provide. Both share one **PostgreSQL** database and one **S3-compatible bucket**.

```
            ┌──────────── Vercel ────────────┐         ┌──── Fly.io / Render / Railway ────┐
Visitors ──►│ Django (config.wsgi), WhiteNoise │        │ python manage.py run_worker        │
            │ static files, serverless         │        │ (WeasyPrint PDFs, exports,         │
            └──────┬──────────────┬────────────┘        │  daily privacy-tier refresh,       │
                   │              │                      │  migrations on deploy)             │
                   ▼              ▼                      └──────┬──────────────┬──────────────┘
            PostgreSQL (Neon)   S3-compatible bucket ◄──────────┘              │
                   ▲            (Cloudflare R2 / S3)  ◄────────────────────────┘
                   │
            Redis (Upstash) — shared cache for rate limits     Email (Resend / Postmark via SMTP)
```

## 1. Services to create

| Need | Recommended | Why | Rough cost |
|---|---|---|---|
| Web hosting | **Vercel** (Pro if you need >10 s requests) | your choice; serverless Django | $0–20/mo |
| Database | **Neon Postgres** (or Vercel Postgres, which is Neon) | serverless-friendly, branching, point-in-time restore | $0–19/mo |
| Files | **Cloudflare R2** (S3 API, no egress fees) or AWS S3 | Vercel has no persistent disk; Vercel Blob isn't S3-compatible | ~$0–5/mo |
| PDF/export worker | **Fly.io** (shared-cpu-1x, 512 MB–1 GB) or Render/Railway | runs the Docker image with WeasyPrint | ~$3–7/mo |
| Shared cache | **Upstash Redis** | login lockout & request limits across serverless instances | $0 |
| Email | **Resend** or **Postmark** (SMTP) | invitations, password resets, approvals | $0–15/mo |
| Domain | everybranch.com (when acquired) | — | — |

All of these are replaceable: the app talks to them through Django's standard database, storage, cache and email settings.

## 2. Environment variables

Set these in **both** Vercel (Project → Settings → Environment Variables) and the worker host.

| Variable | Example | Notes |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` | required |
| `SECRET_KEY` | 50+ random characters | `python -c "import secrets; print(secrets.token_urlsafe(50))"`; same value on web and worker |
| `DATABASE_URL` | `postgresql://user:pass@host/db?sslmode=require` | Neon "pooled" URL for Vercel; direct URL for the worker |
| `ALLOWED_HOSTS` | `everybranch.com,www.everybranch.com,your-app.vercel.app` | comma-separated |
| `CSRF_TRUSTED_ORIGINS` | `https://everybranch.com,https://your-app.vercel.app` | comma-separated, with scheme |
| `SITE_URL` | `https://everybranch.com` | used in emailed links |
| `STORAGE_BUCKET` | `everybranch-media` | enables object storage |
| `STORAGE_ENDPOINT_URL` | `https://<account>.r2.cloudflarestorage.com` | omit for AWS S3 |
| `STORAGE_ACCESS_KEY_ID` / `STORAGE_SECRET_ACCESS_KEY` | from R2/S3 | a key limited to this bucket |
| `STORAGE_REGION` | `auto` (R2) / `us-east-1` | |
| `REDIS_URL` | `rediss://default:…@…upstash.io:6379` | shared cache |
| `TRUSTED_PROXY_COUNT` | `1` (Vercel; default) | proxies in front of the app, so rate limits see the visitor's real address |
| `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | `smtp.resend.com` / `587` / `resend` / API key | |
| `DEFAULT_FROM_EMAIL` | `EveryBranch <hello@everybranch.com>` | verify the domain with the email provider (SPF/DKIM) |
| `MAX_UPLOAD_MB` | `4` on **Vercel** | Vercel limits request bodies to ~4.5 MB (see §7) |

The bucket must be **private** (no public access). EveryBranch serves every file through its own permission checks.

## 3. Database (Neon)

1. Create a project, copy the **pooled** connection string for Vercel and the **direct** one for the worker.
2. Run migrations from the worker host (or locally, pointed at Neon):
   ```bash
   DATABASE_URL=… DJANGO_SETTINGS_MODULE=config.settings.production SECRET_KEY=… python manage.py migrate
   ```
3. Create the first administrator (never use the demo accounts; they're refused in production):
   ```bash
   python manage.py create_admin you@example.com --name "Your Name"
   ```

## 4. Storage (Cloudflare R2)

1. R2 → Create bucket `everybranch-media` (private).
2. R2 → Manage API tokens → "Object Read & Write" scoped to that bucket → set the `STORAGE_*` variables.
3. Enable versioning or a lifecycle copy to a second bucket for backups (docs/backup-and-restore.md).

## 5. Web on Vercel

The repository includes `vercel.json` (routes all requests to `config/wsgi.py`) and `requirements.txt` (generated with `make requirements`; Vercel installs from it).

1. Import the GitHub repository in Vercel. Framework preset: **Other**.
2. Build command: `python manage.py collectstatic --noinput` (WhiteNoise serves the result). Leave the output directory empty.
3. Add the environment variables from §2 (Production and Preview).
4. Deploy, then add your domain under Project → Domains.
5. Preview deployments should use a **Neon branch** database (Neon's Vercel integration does this automatically), never production data.

## 6. Worker on Fly.io

The worker is the same codebase running `python manage.py run_worker`. It needs the system libraries the Dockerfile installs (Pango/HarfBuzz/fonts).

```bash
fly launch --no-deploy --name everybranch-worker
fly secrets set DJANGO_SETTINGS_MODULE=config.settings.production SECRET_KEY=… DATABASE_URL=… \
  STORAGE_BUCKET=… STORAGE_ENDPOINT_URL=… STORAGE_ACCESS_KEY_ID=… STORAGE_SECRET_ACCESS_KEY=… \
  STORAGE_REGION=auto SITE_URL=https://everybranch.com ALLOWED_HOSTS=localhost REDIS_URL=…
```

`fly.toml` essentials:

```toml
app = "everybranch-worker"
[build]
  dockerfile = "Dockerfile"
  build-target = "production"   # slim, non-root image with gunicorn (see Dockerfile)
[deploy]
  release_command = "python manage.py migrate --noinput"
[processes]
  worker = "python manage.py run_worker"
[[vm]]
  memory = "1gb"
```

Run **one** worker to start; it's safe to add more (jobs are claimed with `SKIP LOCKED`). The worker also refreshes privacy tiers daily, as people turn 18 or pass 100 years since birth.

### Alternative: run everything in containers

If you'd rather not use Vercel, the same `production` image runs the website too
(`gunicorn` is its default command) on Fly.io, Render, Railway or any VPS:

```bash
docker build --target production -t everybranch .
docker run --env-file .env.production -p 8000:8000 everybranch            # web
docker run --env-file .env.production everybranch python manage.py run_worker  # worker
docker run --env-file .env.production everybranch python manage.py migrate --noinput
```

The image runs as an unprivileged user, contains no development tools or test code, and has
its static files collected at build time (served by WhiteNoise).

## 7. Known limits on Vercel and how they're handled

| Limit | Effect | Handling |
|---|---|---|
| No persistent disk | uploads would vanish | object storage (§4) |
| ~4.5 MB request body | large photo uploads fail | set `MAX_UPLOAD_MB=4`; backlog: direct-to-bucket presigned uploads |
| No background processes | PDFs/exports can't run on Vercel | worker (§6) |
| Per-instance memory | rate limits wouldn't be shared | Redis cache (§2) |
| Function duration (10 s Hobby / 60 s+ Pro) | very large pages could time out | trees are bounded; heavy work is in the worker |

## 8. Before inviting the family

- [ ] `https://` only; `SECURE_SSL_REDIRECT` and HSTS are on by default in production settings.
- [ ] `python manage.py check --deploy` passes with production variables.
- [ ] Email: send yourself a password reset and an invitation; check SPF/DKIM pass.
- [ ] Storage: upload a photo, then confirm the bucket object isn't publicly readable.
- [ ] Worker: generate a pedigree chart and a book; download both.
- [ ] Backups: confirm Neon PITR and bucket versioning; schedule the nightly `pg_dump` (docs/backup-and-restore.md).
- [ ] Create circles for real families, appoint stewards, set Application Settings (family name, invitation rules).
- [ ] Remove nothing from the audit log, and keep `SECRET_KEY` out of the repository.
- [ ] Legal: have someone qualified review privacy notices if any relatives live in the EU/UK (ADR-0002 §5).
