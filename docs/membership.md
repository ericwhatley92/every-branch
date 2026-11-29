# Membership and administration

Code: `everybranch/membership/`. Decisions: ADR-0002 (circles), ADR-0005 (usernames, member invitations).

## Ways in

1. **Ask to join** (public): name, email, family connection. Protected by a hidden honeypot field, a per-connection limit of 5 requests per hour, and no duplicates per email. The requester gets an acknowledgement email.
2. **An administrator approves** the request (choosing roles, circles and optionally their existing life page), which sends an **invitation**. Administrators can also invite directly.
3. **A member invites a relative** (Invite a Relative). They get an editable, ready-to-paste message with the link and a short description of EveryBranch, plus copy buttons. Members can only grant the Member role and their own circles, and can have at most N open invitations (setting).
4. **Accepting** an invitation (`/join/<token>/`) creates the account with an assigned username, roles, circle memberships and the life-page link. Administrators' invitations sign the person straight in. Member invitations create an account **awaiting approval** (setting: *member invitations need approval*), which an administrator, or a steward of a circle the newcomer joined, approves.

## Invitation security

- Tokens are 256-bit random values (`secrets.token_urlsafe(32)`). Only their SHA-256 is stored; the raw link appears once, on the screen or in the email.
- A link works once, expires after the configured number of days (default 14), and stops working when revoked or renewed.
- Wrong, used, expired and cancelled links all show the same "doesn't work" page (HTTP 410).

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
