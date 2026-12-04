# ADR-0005: Assigned usernames and member invitation links

- Status: **Accepted in principle** (owner request 2026-11-29). The defaults below are open to owner adjustment.

## 1. Usernames are assigned, never chosen

Every account gets a standardized username derived from the person's first and last name. People never pick or edit their own.

- Format: `first.last`, lower case, accents folded to ASCII, other characters removed (`Zoë O'Brien-Hale` → `zoe.obrienhale`). With only one name: `first`.
- Collisions get the next free number: `john.hale`, `john.hale2`, `john.hale3`.
- Assigned when the account is created (seed, `create_admin`, invitation acceptance). It is stable afterwards; a later name change does not rename it. An administrator can reassign it (audited), for example after a marriage or a typo.
- Sign-in stays **by email address**. Email is what people remember, and it's what password reset uses. The username is the public identifier for attribution ("added by priya.lindqvist"), future @mentions and URLs. It is never a credential.

## 2. Members can invite relatives with a link

Delivered in slice 4 alongside the administrator invitation flow.

- Any active member can create an invitation for a named relative: name, optional email, and how they're related. They get a **shareable link** to send however they like (text message, email, in person). If an email is given, the app can also send it.
- After creating the invitation, the member sees a **ready-to-paste message** with a copy button. It contains the link, a short, warm description of what EveryBranch is (a family archive everyone helps write), who is inviting them, and an invitation to join and contribute. The member can edit the wording before copying. The same text is used for the optional email.
- The link carries a single-use, high-entropy token. Only its hash is stored. It expires after a configurable period (default 14 days) and can be revoked by the inviter or an administrator.
- **Default: a member's invitation is a sponsored access request.** The relative opens the link, confirms their details and sets a password, and the account waits in "Awaiting approval" until an administrator or a steward of the relevant circle approves it, with the sponsor shown. Administrators' own invitations activate immediately. A setting lets a small trusted family turn on "member invitations activate immediately".
- The invitation can name the circle(s) to join and the Person record the relative is (pre-linking their account, subject to approval).
- Rate limits: a member can have a limited number of open invitations (default 10). All invitation events are audited.

**Amended 2026-12-03 (owner decision: "open to everyone right now").** The default is now that member invitations **activate immediately**, and inviting needs only `archive.view`, so every active account can invite. Approval stays available as the *member invitations need approval* setting. Because member invitations no longer pass through an administrator, naming a Person on one no longer pre-links the account. Instead, accepting it files a "this is me" link request for an administrator to confirm, since a link widens what the account can see. Inviting is featured as a button at the top of the member menu, a dashboard banner, and "Invite … to join" on the life pages of living, unlinked adults.

**Amended 2026-12-03: shared group links.** Members can also make one link for a group. It works for 24 hours by default (1 hour to 7 days), for up to 10 people by default (at most 50). Because anyone holding it can use it, people who join this way (a) confirm their email before an account exists, (b) get no family circles, so they see living relatives only at the basic level until an administrator or steward adds them, and (c) are listed against the link with what they said about themselves. The sharer or an administrator can cancel a link, which also stops unconfirmed attempts, and a setting turns all shared links off. Details are in docs/membership.md.

## Consequences

- Adds `username` to the user model now (slice 1 era), and invitation/sponsorship models in slice 4.
- No one can impersonate a relative by choosing a misleading username.
