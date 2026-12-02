title: Exports, backups and the audit history (administrators)
audience: editors
summary: Keeping a safe copy of everything, and seeing who changed what.
order: 40
---
## Exports

**[Archive & Exports](/editorial/archive/)** makes a complete, portable copy: every record as
JSON, every original photo and document, a GEDCOM file and a README, so the family history
never depends on this website. Full exports include living relatives' details — store them
privately. Every export is recorded.

Server backups (database and files) are separate; see `docs/backup-and-restore.md` in the
code repository for the routine and how to restore.

## The audit history

**[Audit History](/editorial/audit/)** records important actions: accounts and roles,
approvals and reversals, publishing, moderation, exports and settings. It can't be edited or
deleted. Family historians see the family-tree part; administrators see everything.

## The error log

If something goes wrong on a page, the person sees an apology with a short **reference code**
such as `7F3A-21C9`. Ask them for it, then look it up in
**[Error Log](/editorial/errors/)** (administrators only). Each report says when and where it
happened and which part of the program failed; repeats of the same problem are grouped with a
count, and problems from the print worker appear there too.

Reports never contain what the person typed, passwords, files or family details, only an
account number if they were signed in. Use **Mark as fixed** once a problem is solved: it
disappears from the list, and comes back by itself if it happens again. Reports are deleted
after 90 days.
