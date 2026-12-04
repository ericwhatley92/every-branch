# Security and privacy hardening (slice 7)

What protects the family archive, and how each part is checked. Privacy *rules* live only in
`everybranch/policy/`; this page covers the defences around them.

| Area | Protection | Checked by |
|---|---|---|
| Authorization | Every view declares a capability (`require_cap`); people, facts, items and files go through the policy module | `core/tests/test_authz_matrix.py` walks **every URL**: anonymous visitors are sent to sign in, ordinary members are refused the Editor's Desk, bogus ids never crash. A new URL that isn't classified fails the test. |
| Headers | Strict CSP (`'self'` only, no inline script or style), `frame-ancestors 'none'`, nosniff, same-origin referrer and opener policies, permissions policy; HSTS and secure cookies in production | `core/tests/test_security_headers.py` |
| Caching | Every response to a signed-in user is `private, no-store` | `test_security_headers.py` |
| Sign-in | Argon2 password hashing; django-axes locks an account+IP after repeated failures (case-insensitive usernames); shared Redis cache in production so limits hold across instances | `accounts` tests |
| Uploads | Size limit; content sniffed, not trusted from the extension; only JPEG/PNG/GIF/WebP/TIFF/PDF; SVG/HTML refused; decompression bombs refused; images re-encoded (EXIF/GPS stripped); random storage names; files only served through permission checks; PDFs served with `CSP: sandbox` | `scrapbook` tests |
| Rich text | Markdown rendered then sanitised with nh3 (allow-list of tags; only `href`/`title` on links) | `scrapbook`/`publishing` tests |
| Public site | Renders only frozen published snapshots; living people anonymised | `publishing` tests |
| Exports & PDFs | Three privacy modes; restricted facts never printed; exports contain no emails or password hashes | `printing` tests |
| Error log | Unexpected web and worker errors stored in the archive's own database with a reference code shown on the error page; only time, page path (no query string), error type, scrubbed message (emails blanked) and file/line/function frames (no variables), plus the account id; never form data, cookies or files. Administrators only; 90-day retention | `errors/tests` |
| Audit | Append-only (database trigger refuses updates/deletes) | `audit` tests |
| Production guards | Refuses to start with a weak `SECRET_KEY`, dev tools installed, or demo accounts | `test_project.py`, `devtools` tests |
| Container | `production` image: non-root user, no dev dependencies, no tests or seed tooling needed at runtime | `docker build --target production` |

The public privacy policy (`/privacy/`, `everybranch/home/templates/home/privacy.html`) describes
these protections in plain language. If a change alters what is stored, logged, shared or
shown publicly, update that page and `POLICIES_UPDATED` in `everybranch/home/views.py`.

## Reviews and assessments

- [Security review, December 2026](security/security-review-2026-12.md): two independent code
  review passes, bandit, pip-audit, Django's deploy checks and live probes; findings and
  fixes.
- [Web Server SRG V4R5 assessment](security/web-server-srg-v4r5.md): all 126 DISA web server
  requirements, each marked met, partly met, not met, platform or not applicable, with
  evidence.
- Rate limits: password reset (3 per address and 10 per connection per hour), access requests
  (5 per connection per hour), joining through a shared group link (5 per connection per
  hour) and invitation renewals (3 per invitation per day). All use
  `core/ratelimit.py` and need `REDIS_URL` in production to hold across server instances.
- `/.well-known/security.txt` gives the contact for reporting problems (`SECURITY_CONTACT`).

## Reviewing a change

- New page? Add it under `/family/` or `/editorial/` (or deliberately to the public list in
  `test_authz_matrix.py`) and decorate it with `require_cap`.
- New way of showing a person, fact, photo or story? Go through `policy/` — never filter by
  hand in a view.
- New JavaScript? Put it in `static/js/` (CSP forbids inline scripts) and keep the page usable
  without it.
- Run `make test` and `make e2e`; run `python manage.py check --deploy` with production settings
  before a release.

## Known limitations

- **PDF metadata.** Photos are re-encoded without metadata, but uploaded PDFs are served as
  uploaded (sandboxed, never inline scripts), so a PDF's author/creator fields reach members
  who can see it. Members are told to check scans before uploading; stripping PDF metadata
  at upload is on the backlog.
- **Proxy addresses.** Rate limits and sign-in lockouts use the visitor's address from
  `X-Forwarded-For`, trusting `TRUSTED_PROXY_COUNT` proxies (1 on Vercel). Set it to match
  your hosting, or addresses can be forged (too high) or everyone shares one limit (too low).

## Not done yet (tracked in docs/CHECKLIST.md)

- Two-factor sign-in for administrators.
- Direct-to-bucket presigned uploads (needed for large files on Vercel).
- An external penetration test before the archive holds real family records.
