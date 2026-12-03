# Security review, December 2026

Done 3 December 2026 on `main`. Covered every input, injection, access control and object
access, sessions and configuration, secrets, rate limits, and the live site. The companion
[Web Server SRG V4R5 assessment](web-server-srg-v4r5.md) maps the same evidence to DISA's
web server requirements.

## How it was checked

- **Code review** in two independent passes:
  - inputs and injection;
  - access control, sessions and configuration.

  Each finding was then confirmed by reading the code path end to end.
- **bandit** (Python security linter): 14,011 lines, no high-severity issues. Its two medium
  flags are false positives: a development-only host setting, and the storage check command
  opening our own bucket URL.
- **pip-audit** on `requirements.txt`, which is what production installs: no known
  vulnerabilities.
- **`manage.py check --deploy`** with production settings: no issues. HSTS preload is
  deliberately off (see below).
- **Live probes of https://www.everybranch.com:**
  - headers, cookies, TLS versions and cipher suites, HTTP/2;
  - HTTP methods, error pages, sensitive paths, private URLs, and a forged Host header.

## Result

No high-severity issues. The defences that matter most were already in place:

- **Scripts and links:** a strict Content-Security-Policy (`script-src 'self'`, no inline
  scripts). Markdown is sanitised with nh3. There are no `mark_safe` calls and no open
  redirects.
- **Database queries:** parameterised SQL only.
- **Uploads:** checked by their content, not their name, and stored under random names.
- **Access:** every URL is classified and protected, and an automated matrix test enforces
  it. Contributions are reviewed, and no one can approve their own.
- **Public site:** serves only published snapshots.
- **Sessions and sign-in:**
  - Secure, HttpOnly, SameSite cookies;
  - HSTS for one year including subdomains;
  - TLS 1.2+ only;
  - Argon2 password hashing;
  - sign-in lockout.
- **Secrets:** none in the repository.

## Findings

| # | Severity | Finding | Status |
|---|---|---|---|
| 1 | Medium | Contribution fields had no length limits. Over-long names or places passed submission and review, then crashed the reviewer's Approve (500). | **Fixed.** Form fields match their database columns. A central check covers every route, including the tree's JSON endpoints. Place names and date text are kept within their columns. |
| 2 | Medium | The public-mode GEDCOM export wrote live records (unpublished facts, other names) and ignored the requester's own access level. | **Fixed.** Public mode writes only what the published page says, and never goes beyond what the requester may see. |
| 3 | Medium | Password reset had no rate limit, so it could flood a member's inbox and hurt the sending domain's reputation. | **Fixed.** At most 3 per address and 10 per connection per hour. Past the limit nothing is sent, and the page looks the same. |
| 4 | Low | A line break stored in a name could forge extra records in GEDCOM exports. | **Fixed.** One-line fields fold line breaks to spaces, the central check refuses them, and the exporter folds any that remain. |
| 5 | Low | The access-request confirmation email included the visitor's name, so anyone could send text through our domain. | **Fixed.** The email no longer contains anything from the form. |
| 6 | Low | Renewing an invitation emailed the invitee every time, with no limit. | **Fixed.** At most 3 renewals per invitation per day. |
| 7 | Low | Rate limits used the cache non-atomically and, without Redis, counted per server instance. | **Fixed.** A shared atomic helper (`core/ratelimit.py`), and a warning at start-up if `REDIS_URL` is missing. `REDIS_URL` is set in Vercel (confirmed by the owner, 3 December 2026). |
| 8 | Low | An article's featured-photo title showed to readers who couldn't see that photo. | **Fixed.** The photo and title are shown only to readers who may see the photo. |
| 9 | Info | A crash on an invitation or password-reset link would have kept a working link in the error log. | **Fixed.** Those path segments are replaced before saving. |
| 10 | Info | GEDCOM import accepted any record id as a match. | **Fixed** (only people the reviewer can fully see). Little impact in practice: genealogy reviewers already see everyone in full. |
| 11 | Info | The email-masking pattern ran over full error messages; one redirect put a posted value in a URL without encoding it. | **Fixed.** Messages are shortened first; the value is URL-encoded. |
| 12 | Low | Photo tags and the "where" field saved raw form data into fixed-length columns. | **Fixed.** Limits and one-line folding. |
| 13 | Low | Sign-in lockout counts username and IP together, so rotating IPs or password spraying aren't slowed. | **Open (decision).** Adding username-only lockout would let anyone lock a member out, so it's a trade-off. A per-IP limit with a higher threshold is the likely choice. |
| 14 | Low | Processing one very large photo (up to 60 MP) can use about 0.8 GB of memory. | **Accepted for now.** Phone photos of 48 MP and more are common. Revisit if uploads cause memory errors. |
| 15 | Info | Sessions last 14 days with no idle timeout. Admin actions don't ask for the password again. | **Accepted** (owner decision, 3 December 2026): 14-day sessions are kept for convenience, since suspension ends a member's sessions at once. Recorded against SRG items V-206414 and V-206415. |
| 16 | Info | No multi-factor authentication for administrators. | **Open** (in the backlog). |
| 17 | Info | No alerts on lockouts, errors or logging failure; Vercel request logs aren't kept long. | **Open.** An email to administrators on lockouts and new error reports would cover most of it. |
| 18 | Info | An invitation without an email lets the joiner register any address, unverified. A "this is me" request isn't checked against the person's privacy tier. | **Accepted.** An administrator still approves the account link. |
| 19 | Info | No `/.well-known/security.txt`. | **Fixed.** It's served, with the contact address from `SECURITY_CONTACT`. |
| 20 | Info | Dependency updates weren't automated. | **Fixed.** `.github/dependabot.yml` (weekly Python, monthly npm). After merging a Python update, run `make requirements`. |

### Live-site details

- **TLS:** 1.0 and 1.1 refused; 1.2 and 1.3 accepted. The weak CBC suite AES128-SHA is
  refused; ECDHE-GCM is accepted.
- **HTTP/2:** negotiated. HTTP/1.1 is still accepted, which is Vercel's choice and can't be
  configured.
- **Headers:** CSP, HSTS (`max-age=31536000; includeSubDomains`), `X-Frame-Options: DENY`,
  `nosniff`, `Referrer-Policy: same-origin`, `Permissions-Policy`, and COOP `same-origin`.
- **CSRF cookie:** `Secure; HttpOnly; SameSite=Lax`.
- **HTTP methods:** TRACE returns 405; PUT, DELETE and PROPFIND return 403. OPTIONS returns
  200 with no body, which is harmless.
- **Sensitive paths:** `/admin/`, `/__debug__/`, `/.env` and `/.git/config` return 404. There
  are no directory listings, and a forged Host header is rejected.
- **Private pages:** every one tried redirects to sign-in.
- **Platform headers:** `Server: Vercel` and `x-vercel-id` reveal the host; they can't be
  removed.
- **HSTS preload:** off on purpose, because it's hard to undo. Turn it on with
  `SECURE_HSTS_PRELOAD=true` once you're sure every subdomain will always be HTTPS.

## Regression tests

The fixes are covered by:

- `everybranch/core/tests/test_security_hardening.py`
- `everybranch/printing/tests/test_printing.py` (public GEDCOM, line breaks)
- `everybranch/accounts/tests/test_sign_in.py` (suspension ends sessions)
- `tests/test_project.py` (security.txt)
- the access-control matrix (`everybranch/core/tests/test_authz_matrix.py`)
