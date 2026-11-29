# Backup, restore and handing over the archive

EveryBranch keeps everything in two places:

1. **The PostgreSQL database**: people, claims, relationships, stories, recipes, accounts, audit history.
2. **File storage**: original uploads (`originals/`), display copies (`derived/`), public copies (`public/`) and generated editions (`editions/`). This is `var/media` locally, and object storage (S3 / Vercel Blob / R2) in production.

Back up **both**, on the same schedule. The archive export (below) is a third, application-independent copy.

## Local development

```bash
# Database dump (custom format, compressed)
docker-compose exec db pg_dump -U everybranch -Fc everybranch > backups/everybranch-$(date +%F).dump
# Files
tar czf backups/media-$(date +%F).tgz var/media
```

Restore into a fresh stack:

```bash
make up
docker-compose exec -T db pg_restore -U everybranch -d everybranch --clean --if-exists < backups/everybranch-YYYY-MM-DD.dump
tar xzf backups/media-YYYY-MM-DD.tgz
make migrate
```

## Production

- **Database:** use the provider's automated backups and point-in-time recovery (Neon, Supabase and Vercel Postgres all provide them). Also run a nightly `pg_dump` from the worker host to separate storage, keeping 30 daily and 12 monthly copies:
  ```bash
  pg_dump "$DATABASE_URL" -Fc > everybranch-$(date +%F).dump && aws s3 cp everybranch-*.dump s3://everybranch-backups/db/
  ```
- **Files:** enable versioning on the bucket and replicate (or `rclone sync`) to a second provider or region weekly.
- **Test a restore every quarter** into a scratch database and storage bucket, then sign in and open a few life pages and photos.

## Application-independent archive

Editor's Desk → **Archive Management** → *Export the full archive* creates a ZIP with:

- `data/*.jsonl` (every record type, one JSON object per line),
- `media/originals/` (every upload, byte-for-byte),
- `family.ged` (GEDCOM 5.5.1),
- `manifest.json` (record counts and SHA-256 checksums),
- `README.txt` (how to read it without EveryBranch).

Make one at least yearly and store copies offline with family members. It contains information about living relatives, so keep it private. Every export is recorded in the audit history.

## Handing over to a future maintainer

1. Give them administrator, reviewer and publisher roles (Member Management), or create their account with `python manage.py create_admin`.
2. Transfer ownership of the hosting accounts (Vercel project, database, storage bucket, email provider, worker host) and the domain.
3. Share this repository, `docs/deployment.md`, and the latest archive export.
4. Rotate `SECRET_KEY` and any API keys after the handover.
