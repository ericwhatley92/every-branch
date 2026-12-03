# Web Server SRG V4R5 assessment

Assessed 2026-12-03 against DISA's *Web Server Security Requirements Guide*, Version 4,
Release 5 (10 July 2026), downloaded from the DoD Cyber Exchange. The SRG is the generic
web server baseline; there's no product STIG for Vercel. EveryBranch isn't a DoD system, so
DoD-only items (FIPS modules, DoD PKI) are recorded but treated as accepted risks.

How it was checked: live probes of https://www.everybranch.com (headers, cookies, TLS
versions and suites, HTTP methods, error pages, private URLs), the production settings
(`config/settings/`), `manage.py check --deploy`, bandit, pip-audit, and a code review of
inputs and access control (see [security-review-2026-12.md](security-review-2026-12.md)).

**Platform** means the requirement is about the server, OS or network that Vercel, Neon
or Cloudflare run for us; it can't be verified from outside beyond their attestations.

## Summary

| Status | Count |
|---|---|
| Not met | 12 |
| Partly met | 23 |
| Met | 52 |
| Platform | 27 |
| Not applicable | 12 |
| **Total** | **126** |

High-severity (CAT I) items: V-206387 (met), V-206390 (not met), V-206399 (partly met), V-206431 (met), V-206434 (met), V-279029 (met).

## Not met (12)

| ID | Sev | Requirement | Evidence |
|---|---|---|---|
| V-206366 | CAT II | The web server must use a logging mechanism that is configured to alert the ISSO and SA in the event of a processing failure. | No alert is raised if logging fails (Vercel logs, audit writes). |
| V-206390 | CAT I | The web server must use cryptographic modules that meet the requirements of applicable federal laws, Executive Orders, directives, polici... | Cryptographic modules are not FIPS 140-validated (Vercel TLS, Python/OpenSSL in the function). A DoD requirement; recorded as an accepted risk for a private family archive. |
| V-206391 | CAT II | The web server must use cryptographic modules that meet the requirements of applicable federal laws, Executive Orders, directives, polici... | As V-206390. |
| V-206414 | CAT II | The web server must set an absolute session timeout value of eight hours or less. | Sessions last 14 days (SESSION_COOKIE_AGE); the SRG asks for an absolute limit of 8 hours or less. **Accepted risk** (owner decision, 3 December 2026): members of a family archive sign in occasionally and from personal devices, so two-week sessions are kept. Suspension ends a member's sessions at once. |
| V-206415 | CAT II | The web server must set an inactive timeout for sessions. | No inactivity timeout: a session stays valid until its 14-day age, used or not. **Accepted risk**, as V-206414. |
| V-206424 | CAT II | The web server must use a logging mechanism that is configured to provide a warning to the ISSO and SA when allocated record storage volu... | No warning when log or database storage nears its limit. |
| V-239371 | CAT II | The web server must implement required cryptographic protections using cryptographic modules complying with applicable federal laws, Exec... | As V-206390 (no FIPS-validated modules). |
| V-264340 | CAT II | The web server must alert organization-defined personnel or roles upon detection of unauthorized access, modification, or deletion of aud... | No alert on repeated failed sign-ins or lockouts; they're recorded only. |
| V-264343 | CAT II | The web server must implement multifactor authentication for local; network; and/or remote access to privileged accounts; and/or nonprivi... | No multi-factor authentication for administrators (listed in the backlog). |
| V-264344 | CAT II | The web server must implement multifactor authentication for local; network; and/or remote access to privileged accounts; and/or nonprivi... | As V-264343. |
| V-264361 | CAT II | The web server must restrict a consistent inbound source IP for the entire user session. | Sessions aren't tied to an IP address (members move between home, mobile and work networks); recorded as an accepted design decision. |
| V-264363 | CAT II | The web server must disable HTTP/1.x downgrading. | HTTP/1.1 is still accepted (live probe). This is a Vercel platform behaviour that can't be configured. |

## Partly met (23)

| ID | Sev | Requirement | Evidence |
|---|---|---|---|
| V-206354 | CAT II | The web server must generate information to be used by external applications or entities to monitor and control remote access. | Request logs: Vercel (method, path, status, time, client IP; short retention on the current plan, no export). App events: append-only audit log in Postgres (actor, action, entity, time, before/after; UPDATE/DELETE blocked by a trigger), sign-in attempts and lockouts (django-axes), and the error log (90 days). No external monitoring or alerting is connected. |
| V-206356 | CAT II | The web server must generate, at a minimum, log records for system startup and shutdown, system access, and system authentication events. | Request logs: Vercel (method, path, status, time, client IP; short retention on the current plan, no export). App events: append-only audit log in Postgres (actor, action, entity, time, before/after; UPDATE/DELETE blocked by a trigger), sign-in attempts and lockouts (django-axes), and the error log (90 days). Start-up/shut-down is per function instance and logged only by Vercel. |
| V-206359 | CAT II | The web server must produce log records containing sufficient information to establish what type of events occurred. | Request logs: Vercel (method, path, status, time, client IP; short retention on the current plan, no export). App events: append-only audit log in Postgres (actor, action, entity, time, before/after; UPDATE/DELETE blocked by a trigger), sign-in attempts and lockouts (django-axes), and the error log (90 days). |
| V-206361 | CAT II | The web server must produce log records containing sufficient information to establish where within the web server the events occurred. | Request logs: Vercel (method, path, status, time, client IP; short retention on the current plan, no export). App events: append-only audit log in Postgres (actor, action, entity, time, before/after; UPDATE/DELETE blocked by a trigger), sign-in attempts and lockouts (django-axes), and the error log (90 days). |
| V-206362 | CAT II | The web server must produce log records containing sufficient information to establish the source of events. | Request logs: Vercel (method, path, status, time, client IP; short retention on the current plan, no export). App events: append-only audit log in Postgres (actor, action, entity, time, before/after; UPDATE/DELETE blocked by a trigger), sign-in attempts and lockouts (django-axes), and the error log (90 days). |
| V-206364 | CAT II | The web server must produce log records that contain sufficient information to establish the outcome (success or failure) of events. | Request logs: Vercel (method, path, status, time, client IP; short retention on the current plan, no export). App events: append-only audit log in Postgres (actor, action, entity, time, before/after; UPDATE/DELETE blocked by a trigger), sign-in attempts and lockouts (django-axes), and the error log (90 days). Request outcome (status) is in Vercel logs; sign-in success/failure in the axes log. |
| V-206365 | CAT II | The web server must produce log records containing sufficient information to establish the identity of any user/subject or process associ... | Request logs: Vercel (method, path, status, time, client IP; short retention on the current plan, no export). App events: append-only audit log in Postgres (actor, action, entity, time, before/after; UPDATE/DELETE blocked by a trigger), sign-in attempts and lockouts (django-axes), and the error log (90 days). User identity is recorded on audit events and sign-ins, not on plain request logs. |
| V-206370 | CAT II | The log information from the web server must be protected from unauthorized deletion. | Audit log: deletion blocked by trigger. Error log: pruned after 90 days by design. Vercel logs: platform retention. |
| V-206371 | CAT II | The log data and records from the web server must be backed up onto a different system or media. | Audit and error logs live in Neon Postgres, which keeps point-in-time history (backups on Neon's side). Vercel request logs are not exported or backed up. |
| V-206373 | CAT II | Expansion modules must be fully reviewed, tested, and signed before they can exist on a production web server. | Every dependency is pinned and checked with pip-audit (no known vulnerabilities on 2026-12-03); packages are not signature-verified. |
| V-206399 | CAT I | The web server must generate a unique session identifier for each session using a FIPS 140-2 approved random number generator. | Django database-backed sessions; session key = 32 characters from a CSPRNG (secrets module, ~165 bits), rotated at sign-in. The generator is the OS CSPRNG, not a FIPS-validated module. |
| V-206409 | CAT II | The web server must restrict the ability of users to launch Denial of Service (DoS) attacks against other information systems or networks. | Platform DoS protections are Vercel's. In the app: sign-in lockout after 5 failures; rate limits on password reset, access requests and invitation renewals (core/ratelimit.py, Redis-backed). |
| V-206410 | CAT II | The web server must limit the character set used for data entry. | Forms validate types, choices and lengths; free text accepts Unicode by design (names in any language). See the code review section. |
| V-206412 | CAT II | Warning and error messages displayed to clients must be modified to minimize the identity of the web server, patches, loaded modules, and... | Custom 404/500 pages with no versions or stack traces (live probe). Vercel adds Server: Vercel and x-vercel-id headers, which can't be removed. |
| V-206421 | CAT II | The web server must use a logging mechanism that is configured to allocate log record storage capacity large enough to accommodate the lo... | The error log keeps 90 days and prunes itself; the audit log grows in Neon (storage limit is the Neon plan's). Vercel log storage is the platform's. |
| V-206422 | CAT II | The web server must not impede the ability to write specified log record content to an audit log server. | Nothing blocks a log drain, but none is set up (Vercel log drains need a paid plan). |
| V-206440 | CAT II | The web server must remove all export ciphers to protect the confidentiality and integrity of transmitted information. | The weak suites tested were refused and only modern suites were accepted, but export suites couldn't be offered by the test client. Vercel documents a modern TLS configuration. |
| V-206443 | CAT II | The web server must install security-relevant software updates within 30 days unless the time period is directed by an authoritative sour... | pip-audit shows no known vulnerabilities (2026-12-03); Dependabot opens weekly update pull requests (.github/dependabot.yml), merged by hand; Vercel patches the platform. |
| V-264338 | CAT II | The web server must disable accounts when the accounts are no longer associated to a user. | Administrators suspend accounts that no longer belong to a family member; this is manual. |
| V-264339 | CAT II | The web server must implement the capability to centrally review and analyze audit records from multiple components within the system. | App audit events can be reviewed and filtered in one place (Editor's Desk); platform logs are separate. |
| V-264345 | CAT II | The web server must, for password-based authentication, maintain a list of commonly used, expected, or compromised passwords on an organi... | Passwords are checked against Django's list of ~20,000 common passwords, not a breached-password service. |
| V-264346 | CAT II | The web server must, for password-based authentication, update the list of passwords on an organization-defined frequency. | The common-password list updates only with Django releases. |
| V-264352 | CAT II | The web server must, for password-based authentication, employ automated tools to assist the user in selecting strong password authentica... | Validators explain what's wrong; no strength meter. |

## Met (52)

| ID | Sev | Requirement | Evidence |
|---|---|---|---|
| V-206351 | CAT II | The web server must perform server-side session management. | Django database-backed sessions; session key = 32 characters from a CSPRNG (secrets module, ~165 bits), rotated at sign-in. |
| V-206352 | CAT II | The web server must use encryption strength in accordance with the categorization of data hosted by the web server when remote connection... | Live probe 2026-12-03: TLS 1.0/1.1 refused, TLS 1.2/1.3 accepted; weak CBC suite AES128-SHA refused; ECDHE-GCM accepted; HTTP redirects to HTTPS (308); HSTS max-age=31536000; includeSubDomains. |
| V-206353 | CAT II | The web server must use cryptography to protect the integrity of remote sessions. | Live probe 2026-12-03: TLS 1.0/1.1 refused, TLS 1.2/1.3 accepted; weak CBC suite AES128-SHA refused; ECDHE-GCM accepted; HTTP redirects to HTTPS (308); HSTS max-age=31536000; includeSubDomains. |
| V-206355 | CAT II | The web server must enforce approved authorizations for logical access to hosted applications and resources in accordance with applicable... | All authorization goes through the policy module (capabilities and per-person access levels). Live probe: /family/, /family/tree/, /family/people/, /family/contribute/, /editorial/errors/ redirect to sign-in. See the code review section. |
| V-206360 | CAT II | The web server must produce log records containing sufficient information to establish when (date and time) events occurred. | Every log source records a timestamp (audit events and error reports store UTC timestamps; Vercel logs are timestamped). |
| V-206363 | CAT II | A web server, behind a load balancer or proxy server, must produce log records containing the client IP information as the source and des... | Client IP is taken from X-Forwarded-For with a trusted proxy count of 1 (Vercel), used by the lockout logic; Vercel logs the client IP. |
| V-206368 | CAT II | Web server log files must only be accessible by privileged users. | App logs (audit, error log, sign-ins) are visible only to roles with the full-audit capability; Vercel logs only to the Vercel account owner. |
| V-206369 | CAT II | The log information from the web server must be protected from unauthorized modification. | The audit log is append-only: a database trigger rejects UPDATE and DELETE. Error reports can be marked resolved but not edited. |
| V-206372 | CAT II | All web server files must be verified for their integrity (e.g., checksums and hashes) before becoming part of the production web server. | Production is built only from commits on main by Vercel; dependencies are pinned in uv.lock and requirements.txt (exported from the lock). |
| V-206374 | CAT II | The web server must not perform user management for hosted applications. | The web server (Vercel) performs no user management for the app; the app manages its own accounts. |
| V-206375 | CAT II | The web server must only contain services and functions necessary for operation. | No Django admin, debug toolbar or dev routes in production (tested: tests/test_project.py); live probe: /admin/, /django-admin/, /__debug__/ return 404. |
| V-206376 | CAT II | The web server must not be a proxy server. | vercel.json routes every request to the Django app; nothing is proxied onward. |
| V-206382 | CAT II | The web server must have resource mappings set to disable the serving of certain file types. | Only collected static files are served (WhiteNoise); uploads go to a private bucket via signed links. Live probe: /.env, /.git/config, /static/.env return 404. |
| V-206383 | CAT II | The web server must have Web Distributed Authoring (WebDAV) disabled. | Live probe: PROPFIND, PUT and DELETE are refused (403); no WebDAV. |
| V-206387 | CAT I | The web server must encrypt passwords during transmission. | Live probe 2026-12-03: TLS 1.0/1.1 refused, TLS 1.2/1.3 accepted; weak CBC suite AES128-SHA refused; ECDHE-GCM accepted; HTTP redirects to HTTPS (308); HSTS max-age=31536000; includeSubDomains. Passwords are only ever sent over HTTPS. |
| V-206392 | CAT II | A web server utilizing mobile code must meet DoD-defined mobile code requirements. | Content-Security-Policy allows scripts only from this site (script-src 'self'; object-src 'none'); no third-party or inline scripts. |
| V-206394 | CAT II | Anonymous user access to the web server application directories must be prohibited. | Everything private requires sign-in (live probe above); the public site serves only published snapshots. |
| V-206395 | CAT II | The web server must separate the hosted applications from hosted web server management functionality. | No server management interface is reachable through the site; app administration (editorial pages) is a separate area behind role capabilities. Vercel and Neon consoles are separate, with their own sign-in. |
| V-206396 | CAT II | The web server must invalidate session identifiers upon hosted application user logout or other session termination. | Sign-out flushes the server-side session (Django logout); suspending an account ends its sessions on the next request (inactive users are refused by the auth backend). |
| V-206397 | CAT II | Cookies exchanged between the web server and client, such as session cookies, must have security settings that disallow cookie access out... | Session and CSRF cookies are HttpOnly (live: csrftoken HttpOnly; settings: SESSION_COOKIE_HTTPONLY). |
| V-206398 | CAT II | The web server must accept only system-generated session identifiers. | Django ignores unknown session keys and issues a new one; the key is rotated at sign-in (session fixation protection). |
| V-206400 | CAT II | The web server must generate unique session identifiers that cannot be reliably reproduced. | Django database-backed sessions; session key = 32 characters from a CSPRNG (secrets module, ~165 bits), rotated at sign-in. |
| V-206401 | CAT II | The web server must generate a session ID long enough that it cannot be guessed through brute force. | Django database-backed sessions; session key = 32 characters from a CSPRNG (secrets module, ~165 bits), rotated at sign-in. |
| V-206402 | CAT II | The web server must generate a session ID using as much of the character set as possible to reduce the risk of brute force. | Django database-backed sessions; session key = 32 characters from a CSPRNG (secrets module, ~165 bits), rotated at sign-in. |
| V-206403 | CAT II | The web server must generate unique session identifiers with definable entropy. | Django database-backed sessions; session key = 32 characters from a CSPRNG (secrets module, ~165 bits), rotated at sign-in. |
| V-206404 | CAT II | The web server must augment re-creation to a stable and known baseline. | Every deployment is immutable and rebuilt from git; earlier deployments can be promoted back instantly; settings are environment variables. |
| V-206405 | CAT II | The web server must be built to fail to a known safe state if system initialization fails, shutdown fails, or aborts fail. | Errors fail closed: a generic 500 page with a reference code, no details; missing settings stop start-up (SECRET_KEY, ALLOWED_HOSTS required). |
| V-206411 | CAT II | The web server must display a default hosted application web page, not a directory listing, when a requested web page cannot be found. | Live probe: /static/ and /static/js/ return 404, not a listing. |
| V-206413 | CAT II | Debugging and trace information used to diagnose the web server must be disabled. | DEBUG is off in production (tested); /__debug__/ is 404 live. |
| V-206418 | CAT II | The web server must provide the capability to immediately disconnect or disable remote access to the hosted applications. | An administrator can suspend any account, which ends its sessions immediately; the whole site can be paused or rolled back in Vercel. |
| V-206419 | CAT II | Non-privileged accounts on the hosting system must only access web server security-relevant information and functions through a distinct ... | Security information (audit log, error log, sign-in records) is limited to roles with the full-audit capability. |
| V-206425 | CAT II | The web server must generate log records that can be mapped to Coordinated Universal Time (UTC) or Greenwich Mean Time (GMT). | USE_TZ is on; all timestamps are stored in UTC. |
| V-206426 | CAT II | The web server must record time stamps for log records to a minimum granularity of one second. | Timestamps are stored to the microsecond. |
| V-206427 | CAT II | The web server application, libraries, and configuration files must only be accessible to privileged users. | Secrets live in Vercel environment variables and a git-ignored .env.local, never in the repository (scanned); the code itself is public-viewable by design. |
| V-206428 | CAT II | The web server must prohibit or restrict the use of nonsecure or unnecessary ports, protocols, modules, and/or services. | Live probe 2026-12-03: TLS 1.0/1.1 refused, TLS 1.2/1.3 accepted; weak CBC suite AES128-SHA refused; ECDHE-GCM accepted; HTTP redirects to HTTPS (308); HSTS max-age=31536000; includeSubDomains. TRACE returns 405; WebDAV methods 403. |
| V-206431 | CAT I | The web server must encrypt user identifiers and passwords. | Live probe 2026-12-03: TLS 1.0/1.1 refused, TLS 1.2/1.3 accepted; weak CBC suite AES128-SHA refused; ECDHE-GCM accepted; HTTP redirects to HTTPS (308); HSTS max-age=31536000; includeSubDomains. Passwords are stored as Argon2 hashes. |
| V-206433 | CAT II | The web server must be tuned to handle the operational requirements of the hosted application. | Serverless scaling; query budgets for a large family are covered by performance tests (everybranch/core/tests/test_performance.py). |
| V-206434 | CAT I | The web server must employ cryptographic mechanisms (TLS/DTLS/SSL) preventing the unauthorized disclosure of information during transmiss... | Live probe 2026-12-03: TLS 1.0/1.1 refused, TLS 1.2/1.3 accepted; weak CBC suite AES128-SHA refused; ECDHE-GCM accepted; HTTP redirects to HTTPS (308); HSTS max-age=31536000; includeSubDomains. |
| V-206435 | CAT II | Web server session IDs must be sent to the client using SSL/TLS. | Session and CSRF cookies are Secure (sent only over HTTPS); HSTS on. |
| V-206437 | CAT II | Cookies exchanged between the web server and the client, such as session cookies, must have cookie properties set to prohibit client-side... | HttpOnly on session and CSRF cookies. |
| V-206438 | CAT II | Cookies exchanged between the web server and the client, such as session cookies, must have cookie properties set to force the encryption... | Secure flag on session and CSRF cookies; SameSite=Lax. |
| V-206439 | CAT II | A web server must maintain the confidentiality of controlled information during transmission through the use of an approved TLS version. | Live probe 2026-12-03: TLS 1.0/1.1 refused, TLS 1.2/1.3 accepted; weak CBC suite AES128-SHA refused; ECDHE-GCM accepted; HTTP redirects to HTTPS (308); HSTS max-age=31536000; includeSubDomains. |
| V-206444 | CAT II | All accounts installed with the web server software and tools must have passwords assigned and default passwords changed. | No default accounts: the first administrator is created with their own password (create_admin); demo/seed accounts can't exist in production (seed command not installed; tested). |
| V-264341 | CAT II | The web server must automatically generate audit records of the enforcement actions. | Lockouts (django-axes) and permission changes are recorded; contribution decisions and account changes are in the audit log. |
| V-264342 | CAT II | The web server must require users to be individually authenticated before granting access to the shared accounts or resources. | No shared accounts; every person has their own sign-in. |
| V-264348 | CAT II | The web server must, for password-based authentication, verify when users create or update passwords, that the passwords are not found on... | Validators run whenever a password is set, changed or reset. |
| V-264349 | CAT II | The web server must, for password-based authentication, store passwords using an approved salted key derivation function, preferably usin... | Argon2id (PBKDF2 kept only to read old hashes). |
| V-264350 | CAT II | The web server must, for password-based authentication, require immediate selection of a new password upon account recovery. | Account recovery is a reset link that requires choosing a new password. |
| V-264351 | CAT II | The web server must, for password-based authentication, allow user selection of long passwords and passphrases, including spaces and all ... | No maximum length; spaces and any characters allowed; minimum 10. |
| V-264353 | CAT II | The web server must, for password-based authentication, enforce organization-defined composition and complexity rules. | Length-based policy (minimum 10, not common, not all numbers, not like the name or email), as NIST SP 800-63B recommends over composition rules. |
| V-264362 | CAT II | The web server must use HTTP/2, at a minimum. | Live probe: HTTP/2 negotiated. |
| V-279029 | CAT I | The web server must be a version supported by the vendor. | Django 5.2 LTS (supported to April 2028), Python 3.12, Postgres 18; all vendor-supported. |

## Platform (27)

| ID | Sev | Requirement | Evidence |
|---|---|---|---|
| V-206350 | CAT II | The web server must limit the number of allowed simultaneous session requests. | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. Concurrency and request limits are Vercel's; the app doesn't limit concurrent sessions per user. |
| V-206357 | CAT II | The web server must initiate session logging upon start up. | Vercel request logging is always on. |
| V-206367 | CAT II | The web server must use the internal system clock to generate time stamps for log records. | Timestamps come from the platform clocks (Vercel, Neon). |
| V-206377 | CAT II | The web server must provide install options to exclude the installation of documentation, sample code, example applications, and tutorials. | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. |
| V-206378 | CAT II | Web server accounts not utilized by installed features (i.e., tools, utilities, specific services, etc.) must not be created and must be ... | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. |
| V-206379 | CAT II | The web server must provide install options to exclude installation of utility programs, services, plug-ins, and modules not necessary fo... | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. |
| V-206380 | CAT II | The web server must have Multipurpose Internet Mail Extensions (MIME) that invoke OS shell programs disabled. | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. No CGI or shell handlers exist. |
| V-206384 | CAT II | The web server must protect system resources and privileged operations from hosted applications. | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. Each function runs isolated. |
| V-206385 | CAT II | Users and scripts running on behalf of users must be contained to the document root or home directory tree of the web server. | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. |
| V-206386 | CAT II | The web server must be configured to use a specified IP address and port. | Vercel listens on 443 (and 80 for the redirect). |
| V-206389 | CAT II | Only authenticated system administrators or the designated PKI Sponsor for the web server must have access to the web servers private key. | TLS certificates and keys are managed by Vercel. |
| V-206393 | CAT II | Web server accounts accessing the directory tree, the shell, or other operating system functions and utilities must only be administrativ... | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. |
| V-206406 | CAT II | The web server must provide a clustering capability. | Vercel runs as many function instances as needed. |
| V-206407 | CAT II | Information at rest must be encrypted using a DOD-accepted algorithm to protect the confidentiality and integrity of the information. | Neon and Cloudflare R2 encrypt data at rest (AES-256, per their documentation). |
| V-206417 | CAT II | The web server must restrict inbound connections from nonsecure zones. | All traffic arrives through Vercel's edge over HTTPS. |
| V-206432 | CAT II | The web server must be protected from being stopped by a non-privileged user. | Runs on Vercel serverless functions behind Vercel's edge; the OS, web server and process model are Vercel's. |
| V-206436 | CAT II | Web server cookies, such as session cookies, sent to the client using SSL/TLS must not be compressed. | TLS compression is not used by modern TLS 1.2/1.3 stacks; Vercel terminates TLS. |
| V-206441 | CAT II | The web server must maintain the confidentiality and integrity of information during preparation for transmission. | TLS from the browser to Vercel; Vercel to Neon and R2 over TLS. |
| V-206442 | CAT II | The web server must maintain the confidentiality and integrity of information during reception. | As V-206441. |
| V-264355 | CAT II | The web server must protect nonlocal maintenance sessions by separating the maintenance session from other network sessions with the syst... | Maintenance is only through the Vercel and Neon consoles, separate from the site. |
| V-264356 | CAT II | The web server must include only approved trust anchors in trust stores or certificate stores managed by the organization. | Trust stores are the platform's and Python's defaults. |
| V-264357 | CAT II | The web server must provide protected storage for cryptographic keys with organization-defined safeguards and/or hardware protected key s... | Secrets are encrypted Vercel environment variables; TLS keys are managed by Vercel. |
| V-264358 | CAT II | The web server must synchronize system clocks within and between systems or system components. | Platform clocks (Vercel, Neon) are synchronised by the providers. |
| V-264359 | CAT II | The web server must compare the internal system clocks on an organization-defined frequency with organization-defined authoritative time ... | As V-264358. |
| V-264364 | CAT II | The web server must interpret and normalize ambiguous HTTP requests or terminate the TCP connection. | Request parsing and normalisation happen at Vercel's edge. |
| V-264365 | CAT II | The web server must terminate the connection if server-level exceptions are triggered when handling requests to prevent HTTP request smug... | Connection handling is Vercel's; the app returns a generic 500 page on errors. |
| V-279028 | CAT II | The web server must uniquely identify and authenticate source by organization, system, application, and/or individual for information tra... | Maintenance access is authenticated by Vercel and Neon. |

## Not applicable (12)

| ID | Sev | Requirement | Evidence |
|---|---|---|---|
| V-206381 | CAT II | The web server must allow the mappings to unused and vulnerable scripts to be removed. | No script mappings (serverless WSGI app). |
| V-206388 | CAT II | The web server must perform RFC 5280-compliant certification path validation. | No client-certificate authentication. Outbound TLS (database, storage, email) uses default certificate verification. |
| V-206408 | CAT II | The web server document directory must be in a separate partition from the web servers system files. | Serverless; no disk partitions. |
| V-206416 | CAT II | Remote access to the web server must follow access policy or work in conjunction with enterprise tools designed to enforce policy require... | No remote administration of the server itself; platform access is through Vercel/Neon accounts. |
| V-206423 | CAT II | The web server must be configurable to integrate with an organizations security infrastructure. | No organisational security infrastructure to integrate with. |
| V-206430 | CAT II | The web server must only accept client certificates (user and machine) issued by DOD PKI or DOD-approved PKI Certificate Authorities (CAs). | No client certificates (not a DoD system). |
| V-206445 | CAT II | The web server must be configured in accordance with the security configuration settings based on DoD security configuration or implement... | Not a DoD system. |
| V-264337 | CAT II | The web server must disable accounts when the accounts have expired. | Accounts don't expire; access is ended by suspending. |
| V-264347 | CAT II | The web server must, for password-based authentication, update the list of passwords when organizational passwords are suspected to have ... | No organisational password list. |
| V-264354 | CAT II | The web server must, for public key-based authentication, implement a local cache of revocation data to support path discovery and valida... | No public-key authentication. |
| V-264360 | CAT II | The web server must restrict a consistent inbound source IP for the entire management session. | No management sessions through the site. |
| V-264366 | CAT II | The web server must only use forward proxies that route HTTP/2 requests upstream. | No forward proxy. |
