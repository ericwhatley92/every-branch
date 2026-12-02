# Deploying EveryBranch (Vercel + Neon + a PDF worker)

This guide takes you from a working local copy to a live family archive. Follow the steps in
order: each one ends with a check, so a mistake shows up where it was made, not three steps
later.

The website runs on **Vercel**. Book/chart PDFs and archive exports run in a small **worker**
on a container host, because WeasyPrint needs system libraries Vercel's Python runtime doesn't
provide. Both share one **Neon Postgres** database and one private **S3-compatible bucket**.

```
            ┌──────────── Vercel ────────────┐         ┌──── Fly.io / Render / Railway ────┐
Visitors ──►│ Django (config.wsgi), WhiteNoise │        │ python manage.py run_worker        │
            │ static files, serverless         │        │ (WeasyPrint PDFs, exports,         │
            └──────┬──────────────┬────────────┘        │  daily privacy-tier refresh,       │
                   │              │                      │  migrations on deploy)             │
                   ▼              ▼                      └──────┬──────────────┬──────────────┘
            PostgreSQL (Neon)   S3-compatible bucket ◄──────────┘              │
             pooled  ▲  direct  (Cloudflare R2 / S3)  ◄────────────────────────┘
                     │
            Redis (Upstash) — shared cache for rate limits     Email (Resend / Postmark via SMTP)
```

**Time needed:** about two hours the first time, most of it waiting for DNS and email
verification.

## 0. Before you start

You need:

- the code pushed to GitHub (Vercel deploys from there);
- accounts at Vercel, Neon, Cloudflare (or AWS), Fly.io, Upstash and Resend (or Postmark);
- the domain you'll use (e.g. `everybranch.com`) and access to its DNS settings;
- Docker and `make` working locally (`make test` passes);
- a password manager entry ready for the production `SECRET_KEY` and service keys.

**Never put a real secret in the repository.** `.env`, `.env.local` and `.env.*.local` are
git-ignored; keep production values only in Vercel, Fly and your password manager.

Generate the production secret key once and store it in your password manager:

```bash
docker-compose run --rm web python -c "import secrets; print(secrets.token_urlsafe(50))"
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

All of these are replaceable: the app talks to them through Django's standard database,
storage, cache and email settings.

## 2. Environment variables

Set these in **both** Vercel (Project → Settings → Environment Variables) and the worker host,
except where the notes say otherwise. Collect them as you go through steps 3–7.

| Variable | Example | Notes |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` | required |
| `SECRET_KEY` | 50+ random characters | from step 0; **same value** on web and worker. Production refuses to start with a short or `dev-`/`test-` key |
| `DATABASE_URL` | `postgresql://user:pass@ep-…-pooler.region.aws.neon.tech/neondb?sslmode=require` | **Vercel:** the *pooled* URL (host contains `-pooler`). **Worker:** the *direct* URL (no `-pooler`) |
| `ALLOWED_HOSTS` | `everybranch.com,www.everybranch.com,your-app.vercel.app` | comma-separated, no scheme |
| `CSRF_TRUSTED_ORIGINS` | `https://everybranch.com,https://your-app.vercel.app` | comma-separated, **with** `https://`. Without it, signing in on the live site fails the CSRF check |
| `SITE_URL` | `https://everybranch.com` | used in emailed links; no trailing slash |
| `STORAGE_BUCKET` | `everybranch-media` | turns on object storage; without it files go to local disk (lost on Vercel) |
| `STORAGE_ENDPOINT_URL` | `https://<account-id>.r2.cloudflarestorage.com` | omit for AWS S3 |
| `STORAGE_ACCESS_KEY_ID` / `STORAGE_SECRET_ACCESS_KEY` | from R2/S3 | a key limited to this one bucket |
| `STORAGE_REGION` | `auto` (R2) / `us-east-1` | |
| `REDIS_URL` | `rediss://default:…@…upstash.io:6379` | shared cache; note `rediss://` (TLS) |
| `TRUSTED_PROXY_COUNT` | `1` (Vercel; default) | proxies in front of the app, so rate limits see the visitor's real address. Too high lets visitors forge addresses; too low makes everyone share one limit |
| `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | `smtp.resend.com` / `587` / `resend` / API key | |
| `DEFAULT_FROM_EMAIL` | `EveryBranch <hello@everybranch.com>` | the domain must be verified with the email provider (SPF/DKIM) |
| `MAX_UPLOAD_MB` | `4` on **Vercel** | Vercel limits request bodies to ~4.5 MB (see §9) |
| `DB_CONN_MAX_AGE` | leave unset (`0`) on Vercel; `60` on the worker | how long a connection is reused. Serverless functions must not hold connections |
| `SECURE_HSTS_PRELOAD` | leave unset | opt in only once you're sure the domain will be HTTPS-only forever |
| `TIME_ZONE` | `America/Chicago` | optional; the family's home time zone for dates shown |

The bucket must be **private** (no public access). EveryBranch serves every file through its
own permission checks.

## 3. Database (Neon)

### 3a. Create the project

Either in the Neon console (**New project** → Postgres 17, region closest to your Vercel
region, e.g. AWS `us-east-1` for Vercel `iad1`), or from this repository with the Neon CLI:

```bash
npx neon@latest auth            # opens a browser to sign in
npx neon@latest init -y --org-id <org-id> --project-id <project-id> --branch production --services postgres
npx neon@latest deploy          # provisions Postgres and writes its URLs to .env.local
```

This repository is already linked (`neon.ts` declares the services; `.neon`, git-ignored,
names the org, project and branch), so on a new computer you only need `auth` and
`npx neon@latest env pull`. `.env.local` then holds `DATABASE_URL` (pooled) and
`DATABASE_URL_UNPOOLED` (direct). No Node on your computer? Run the CLI in a container:
`docker run --rm -it --network host -v ~/.config/neon:/root/.config/neon -v "$PWD":/app -w /app node:22 npx neon@latest …`.

The repository also has Neon's agent skills for Claude Code (`.claude/skills/neon*`) and the
Neon MCP server (`.mcp.json`, server address only; it asks you to sign in to Neon on first
use). Refresh the skills with `npx neon@latest skills update -y`.

Neon gives every project a `production` branch. Use it only for the live site; preview and
experiment on other branches (§3d).

### 3b. Copy the two connection strings

Console → your project → **Connect**:

- **Pooled** (toggle "Connection pooling" on): host contains `-pooler`. This goes in Vercel's
  `DATABASE_URL`. Each serverless request opens a short-lived connection; the pooler keeps
  Neon from running out of connections.
- **Direct** (pooling off): goes in the worker's `DATABASE_URL`, and is what you use for
  migrations, `pg_dump` and restores.

Both must end with `?sslmode=require`.

EveryBranch reads `DATABASE_URL` and adjusts itself (`config/settings/base.py`): connections
aren't kept open between requests, and on a pooled host it turns off server-side cursors,
which PgBouncer's transaction mode can't support (archive exports would otherwise fail).

### 3c. Create the tables and the first administrator

From your computer, with the Neon URLs in `.env.local` (where `neon deploy` and
`neon env pull` put them):

```bash
make neon-check      # tests the pooled and the direct connection (read/write, nothing kept)
make neon-migrate    # creates all tables, over the direct connection
make neon-admin EMAIL=you@example.com NAME="Your Name"   # asks for a password twice
```

These run inside the development container but connect to Neon instead of the local
database. Migrations and `neon-admin` use `DATABASE_URL_UNPOOLED`: schema changes must not
go through the pooler. `make neon-admin` must be run in a real terminal (it prompts for the password).
Never load demo data into Neon: the demo accounts are refused in production anyway.

**Check:** Neon console → **Tables** shows `accounts_user` with one row.

### 3d. Branches for previews and testing

- Neon's **Vercel integration** (Vercel → Integrations → Neon) creates a database branch for
  each preview deployment and sets its `DATABASE_URL` automatically. Use it, so previews
  never touch family data.
- To test a risky migration: Neon console → **Branches** → **Create branch** from
  `production`, point `.env.local` at it, run `make neon-migrate`, check, then delete the
  branch.

### 3e. Backups

Neon keeps point-in-time history (the window depends on your plan; check Settings → Storage). That isn't a
backup you control, so also schedule the nightly `pg_dump` in docs/backup-and-restore.md
using the **direct** URL.

## 4. Storage (Cloudflare R2)

1. Cloudflare dashboard → **R2** → **Create bucket** → name `everybranch-media`, location
   automatic. Leave **Public access** off.
2. R2 → **Manage R2 API tokens** → **Create API token** → permission **Object Read & Write**,
   **Apply to specific buckets only** → `everybranch-media`. Copy the access key ID, secret
   and the S3 endpoint (`https://<account-id>.r2.cloudflarestorage.com`) into the `STORAGE_*`
   variables.
3. Turn on object versioning, or a lifecycle copy to a second bucket, for backups
   (docs/backup-and-restore.md).

**Check:** opening `https://<account-id>.r2.cloudflarestorage.com/everybranch-media/` in a
browser is refused.

## 5. Shared cache (Upstash Redis)

1. Upstash console → **Create database** → Redis, region next to Vercel's, TLS on.
2. Copy the **`rediss://`** connection string into `REDIS_URL` (Vercel and worker).

Without it, each Vercel instance counts sign-in failures separately, so lockouts are weaker.

## 6. Email (Resend)

1. Resend → **Domains** → **Add domain** → add the DNS records it shows (SPF, DKIM, and the
   return-path record) at your DNS provider. Wait until it says **Verified**.
2. Resend → **API keys** → create a key with **Sending access** for that domain.
3. Set `EMAIL_HOST=smtp.resend.com`, `EMAIL_PORT=587`, `EMAIL_HOST_USER=resend`,
   `EMAIL_HOST_PASSWORD=<the API key>`, `DEFAULT_FROM_EMAIL=EveryBranch <hello@your-domain>`.

## 7. Web on Vercel

The repository includes `vercel.json` (routes every request to `config/wsgi.py`) and
`requirements.txt` (Vercel installs from it). After changing dependencies, run
`make requirements` and commit the result.

1. Vercel → **Add New → Project** → import the GitHub repository.
   Framework preset: **Other**. Root directory: the repository root.
2. **Build settings:** leave them as they are. `vercel.json` uses Vercel's `builds` setting,
   so Vercel ignores the dashboard's Build Command and never runs `collectstatic`. That's
   expected: production settings notice the missing manifest and WhiteNoise serves the logo,
   stylesheets and scripts straight from the apps' `static` folders (tested in
   `tests/test_project.py`). Docker images do run `collectstatic` and get hashed file names.
3. **Environment Variables:** add everything from §2 for **Production** (pooled
   `DATABASE_URL`). For **Preview**, rely on the Neon integration's branch URL, never the
   production one.
4. **Deploy.** The first build takes a few minutes.
5. **Domains:** Project → Settings → Domains → add `everybranch.com` and `www.everybranch.com`,
   and create the DNS records Vercel shows. Add both names to `ALLOWED_HOSTS` and
   `CSRF_TRUSTED_ORIGINS`, then redeploy.

**Check:**
- `https://your-app.vercel.app/` shows the home page with the EveryBranch logo.
- Sign in as the administrator from §3c.
- A "Bad Request (400)" means the host is missing from `ALLOWED_HOSTS`; a "CSRF verification
  failed" after signing in means the origin is missing from `CSRF_TRUSTED_ORIGINS`.
- Vercel → Deployments → the deployment → **Logs** shows any start-up error, such as a
  missing `SECRET_KEY`.

## 8. Worker on Fly.io

The worker is the same codebase running `python manage.py run_worker`. It makes PDFs and
exports, refreshes privacy tiers daily (as people turn 18 or pass 100 years since birth), and
runs migrations on each deploy.

```bash
fly auth login
fly launch --no-deploy --name everybranch-worker      # say no to databases/Redis it offers
fly secrets set DJANGO_SETTINGS_MODULE=config.settings.production SECRET_KEY=… \
  DATABASE_URL=<direct Neon URL> DB_CONN_MAX_AGE=60 \
  STORAGE_BUCKET=… STORAGE_ENDPOINT_URL=… STORAGE_ACCESS_KEY_ID=… STORAGE_SECRET_ACCESS_KEY=… \
  STORAGE_REGION=auto SITE_URL=https://everybranch.com ALLOWED_HOSTS=localhost \
  CSRF_TRUSTED_ORIGINS=https://everybranch.com REDIS_URL=… \
  EMAIL_HOST=… EMAIL_HOST_USER=… EMAIL_HOST_PASSWORD=… DEFAULT_FROM_EMAIL=…
fly deploy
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

Run **one** worker to start; it's safe to add more (jobs are claimed with `SKIP LOCKED`).

**Check:** `fly logs` shows the worker waiting for jobs. Then on the live site go to
**Print and Export**, request a pedigree chart, and download it once it's ready.

### Alternative: run everything in containers

If you'd rather not use Vercel, the same `production` image runs the website too
(`gunicorn` is its default command) on Fly.io, Render, Railway or any VPS:

```bash
docker build --target production -t everybranch .
docker run --env-file .env.production -p 8000:8000 everybranch            # web
docker run --env-file .env.production everybranch python manage.py run_worker  # worker
docker run --env-file .env.production everybranch python manage.py migrate --noinput
```

Use the **direct** Neon URL for all three, and set `DB_CONN_MAX_AGE=60`. The image runs as
an unprivileged user, contains no development tools or test code, and has its static files
collected at build time (served by WhiteNoise).

## 9. Known limits on Vercel and how they're handled

| Limit | Effect | Handling |
|---|---|---|
| No persistent disk | uploads would vanish | object storage (§4) |
| ~4.5 MB request body | large photo uploads fail | set `MAX_UPLOAD_MB=4`; backlog: direct-to-bucket presigned uploads |
| No background processes | PDFs/exports can't run on Vercel | worker (§8) |
| Per-instance memory | rate limits wouldn't be shared | Redis cache (§5) |
| Function duration (10 s Hobby / 60 s+ Pro) | very large pages could time out | trees are bounded; heavy work is in the worker |
| Many short-lived connections | Postgres connection limit | Neon pooled URL, `DB_CONN_MAX_AGE=0` (§3b) |

## 10. Updating the live site

1. Run `make test` and `make e2e` locally.
2. If the change adds migrations, try them on a Neon branch first (§3d).
3. Push to `main`. Vercel redeploys the website; `fly deploy` the worker, whose release
   command applies the migrations.
4. Website and worker must run the same version: deploy the worker straight after Vercel.
5. If something breaks, Vercel → Deployments → previous deployment → **Promote to
   Production**, and `fly releases` / `fly deploy --image <previous image>` for the worker.
   Restore data only with docs/backup-and-restore.md.

## 11. Troubleshooting

| Symptom | Likely cause |
|---|---|
| Vercel log: `Production requires a strong, unique SECRET_KEY` | `SECRET_KEY` missing, shorter than 40 characters, or starts with `dev-`/`test-` |
| `Bad Request (400)` | the domain isn't in `ALLOWED_HOSTS` |
| `CSRF verification failed` | the `https://` origin isn't in `CSRF_TRUSTED_ORIGINS` |
| `connection … SSL … required` | the database URL is missing `?sslmode=require` |
| `too many connections` | Vercel is using the direct URL; switch to the pooled one |
| exports fail with `cursor … does not exist` | the worker is on the pooled URL; give it the direct one |
| uploaded photos disappear after a deploy | `STORAGE_BUCKET` not set, so files went to the function's temporary disk |
| PDFs stay "Waiting" | the worker isn't running, or has a different `DATABASE_URL` |
| password-reset emails never arrive | domain not verified with the email provider, or wrong `EMAIL_*` values |

## 12. Before inviting the family

- [ ] `https://` only; `SECURE_SSL_REDIRECT` and HSTS are on by default in production settings.
- [ ] `python manage.py check --deploy` passes with production variables.
- [ ] Email: send yourself a password reset and an invitation; check SPF/DKIM pass.
- [ ] Storage: upload a photo, then confirm the bucket object isn't publicly readable.
- [ ] Worker: generate a pedigree chart and a book; download both.
- [ ] Backups: confirm Neon point-in-time restore and bucket versioning; schedule the nightly
      `pg_dump` (docs/backup-and-restore.md), then practise one restore to a Neon branch.
- [ ] Create circles for real families, appoint stewards, set Application Settings (family
      name, invitation rules).
- [ ] Read the public Privacy and Accessibility pages and make sure they match how you run
      the archive.
- [ ] Remove nothing from the audit log, and keep `SECRET_KEY` out of the repository.
- [ ] Legal: have someone qualified review privacy notices if any relatives live in the EU/UK
      (ADR-0002 §5).
