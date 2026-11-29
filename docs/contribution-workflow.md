# Contribution and review workflow

How changes reach the historical record (SPEC §21–23). Code: `everybranch/contributions/`.

## The two layers

- **Historical record** (people, names, life events, relationships, sources): every change is a *proposal* reviewed by a Genealogy Reviewer. Nothing changes until it's approved.
- **Family scrapbook** (photos, memories, recipes; slice 3): appears immediately to family members, with moderation afterwards.

## What members can propose ("Add to Our Book")

| Form | Operation | Notes |
|---|---|---|
| Add a life event or detail | `add_fact` | birth, death, residence, occupation, military… |
| Suggest a correction | `correct_fact` | targets one existing claim; the old claim is never overwritten |
| Add a relative | `add_person` | parent, child or partner; possible-duplicate warning first |
| Suggest a relationship | `add_parent_link` / `add_union` | connects two existing people; cycle and duplicate checks |
| Add another name | `add_name` | maiden, married, nickname, alias… |
| Add a historical source | `add_source` | optionally cited for a specific claim |

Every form asks **"How do you know?"** and optionally where the information came from: an existing source, or a new one described in plain words (original record / copy or index / book or website / family memory).

Members can only contribute about people they can see in full (ADR-0002). Restricted claims can't be targeted.

## States

`draft → submitted → under review ⇄ needs information → approved | partially approved | not accepted`, or `withdrawn` by the contributor before any decision.

Each item in a submission is decided separately (**partial approval**). The submission's status is derived from its items.

## Reviewing

The reviewer sees the current record next to the suggestion, with the evidence, integrity errors ("can't be approved") and warnings ("worth checking"). When approving a fact change they choose:

- **Show the new value; keep the old one as an alternative** (default)
- **Keep the current value; record the new one as an alternative**
- **Replace the old value (it was a mistake)**: the old claim is marked *superseded*, not deleted

plus a **confidence** (verified / probable / unverified / disputed). Approval and confidence are independent. An optional "mark both as disputed" records conflicting evidence.

**Stale proposals:** each proposal remembers the version of the record it was written against. If the record changed since, approval requires the reviewer to confirm they've checked the current record (SPEC §23: "do not silently overwrite").

**Integrity** is re-checked at approval time against the current archive, and a database trigger independently rejects ancestry cycles.

**Asking questions:** "Ask for more information" sets the status to *needs information*, emails the contributor (local inbox in development) and opens a reply box for them. Their reply returns it to review.

**Reversing an approval:** reviewers can reverse an approved item with a reason. Whatever it added is *retracted* (kept, hidden), and whatever it replaced is restored. Both the original approval and the reversal stay in the audit history.

## Audit

Submissions, questions, replies, approvals (with before/after), rejections, reversals and withdrawals are written to the append-only audit history under *Family tree and evidence*.

## Known limitations (v1)

- Reversing an "add a relative" approval hides the new person (restricted) rather than deleting them, since other records may already refer to them.
- No merge workflow for duplicates yet (warnings only; SPEC §34).
- Reviewers see all proposals archive-wide; steward-scoped review is planned (ADR-0002 §2).
