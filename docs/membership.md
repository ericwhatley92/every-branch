# Membership and administration

Code: `everybranch/membership/`. Decisions: ADR-0002 (circles), ADR-0005 (usernames, member invitations).

## Ways in

1. **Ask to join** (public): name, email, family connection. Protected by a hidden honeypot field, a per-connection limit of 5 requests per hour, and no duplicates per email. The requester gets an acknowledgement email.
2. **An administrator approves** the request (choosing roles, circles and optionally their existing life page), which sends an **invitation**. Administrators can also invite directly.
3. **Any member invites a relative** (the **+ Invite a Relative** button at the top of the member menu, the dashboard's "Bring the family in" banner, or **Invite … to join** on a living, unlinked adult's life page, which pre-fills the name). They get an editable, ready-to-paste message with the link and a short description of EveryBranch, plus copy buttons. Inviting needs only `archive.view`, so every active account can do it. Members can only grant the Member role and their own circles, and can have at most N open invitations (setting).
4. **Accepting** an invitation (`/join/<token>/`) creates the account with an assigned username, roles and circle memberships. Administrators' invitations link the account to the named life page directly; a member's invitation only files a "this is me" **link request** for an administrator to confirm, because a link widens what the account can see. Since 3 December 2026 member invitations activate straight away (owner decision: inviting is open to everyone; migration `membership.0002`). An administrator can turn *member invitations need approval* back on in Settings, and accounts then wait for an administrator or a steward of a circle the newcomer joined.

## Invitation security

- Tokens are 256-bit random values (`secrets.token_urlsafe(32)`). Only their SHA-256 is stored; the raw link appears once, on the screen or in the email.
- A link works once, expires after the configured number of days (default 14), and stops working when revoked or renewed.
- Wrong, used, expired and cancelled links all show the same "doesn't work" page (HTTP 410).

## Shared (group) links

Added 2026-12-03 at the owner's request, for pasting one link into a family chat (`SharedLink`, `SharedLinkJoin`; services `create_shared_link`, `request_shared_join`, `confirm_shared_join`).

- Any member can make one from **Invite a Relative → Or share one link with a group**: it works for 1 hour, **24 hours** (default) or 7 days, for 1–50 people (default 10). Members can have 3 working at once. The token is 256-bit and only its SHA-256 is stored, like other invitations.
- Opening it (`/join/group/<token>/`) asks for name, how they're related, email and password. **No account exists yet**: we store those details with the password already hashed, and email a confirmation link (`/join/confirm/<token>/`, valid 3 days, also hash-only). Opening the email link shows a "Confirm and join" button, so mail scanners that follow links don't create accounts; pressing it creates the account. Password hashes of attempts never confirmed are wiped.
- The account gets the Member role and **no family circles**, so it sees living relatives only at the basic level until an administrator or steward adds it to a circle. It isn't linked to any life page. The *member invitations need approval* setting applies here too.
- Each attempt counts towards the use limit; trying again with the same email replaces the earlier attempt. Joining is rate-limited (5 per connection per hour) and has a honeypot field. Existing account emails are refused.
- The sharer or any administrator can cancel a link. Cancelling also stops people who haven't confirmed yet. **Shared links** on the Editor's Desk Invitations page lists every link, who used it and what they said about themselves; the member page shows "Joined through X's shared link". Settings → *Members can share a group invitation link* turns them all off at once. Every step is audited.

## Account lifecycle

`active` · `pending` (awaiting approval) · `suspended` · `deactivated`. Only `active` accounts can sign in, and a status change ends existing sessions on their next request. Administrators can't suspend or demote themselves.

## Administration screens (Editor's Desk)

| Screen | Who | What |
|---|---|---|
| Access Requests | Administrator | requests; accounts awaiting approval; "This is me" requests |
| Invitations | Administrator | all invitations with status; resend / revoke; direct invites |
| Member Management | Administrator | roles, status, username reassignment, life-page link, circle memberships and stewards |
| Family Circles | Administrator (all) · stewards (their own, from Account Settings) | anchors in the tree, coverage, members, approvals |
| Application Settings | Administrator | family name, invitation lifetime, approval rule, invitation limit |

Everything above is recorded in the audit history (category *Accounts and access*).

## Production notes

- Configure real email delivery (see docs/deployment.md). Invitation and approval emails are essential.
- The access-request rate limit uses Django's cache. On multi-instance hosting (e.g. serverless), configure a shared cache (Redis/Upstash) or put the form behind the host's rate limiting.
