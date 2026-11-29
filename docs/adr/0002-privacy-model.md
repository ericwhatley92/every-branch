# ADR-0002: Privacy model — shared historical archive, stewarded family circles

- Status: **Accepted** (owner confirmation 2026-11-29)
- Context: SPEC §11, §29, §30; owner's answer: members should see the basic facts of living relatives and everything about deceased people; children's information must be heavily restricted and comply with applicable law; the owner wants something like branch-level control "where a person or people can find spots in the tree and control access there", that stays inviting and scales.

## Decision

Separate the **historical archive** (shared) from **living people's details** (stewarded by family circles).

### 1. Three tiers of people

| Tier | Who | All active members see | Full details visible to |
|---|---|---|---|
| **Historical** | deceased people | everything not individually marked *restricted* | — (everyone in tier) |
| **Living adult** | living, or unknown status and plausibly living, aged 18+ | preferred name, relationships, birth **year**, profile photo | the person themself (linked account), members of a **circle that covers them**, that circle's stewards, archive-wide reviewers and admins |
| **Living minor** | under 18, or unknown status and plausibly under 18 | a "Private" placeholder in the tree, with relationships only | first name + relationship to members of covering circles; full details and photos only to their parents/guardians (linked accounts), covering-circle stewards, and admins |

- "Plausibly living": unknown status, no death fact, and born less than 100 years ago or no birth date at all.
- "Plausibly minor": living and born within the last 18 years, or living with no birth date and a parent born within the last 45 years.
- **Living people never appear on public pages** except as frozen text a publisher approved with consent recorded. Minors never appear publicly at all.

### 2. Family circles (the "spots in the tree")

A **circle** is a trusted group of members who look after the living people in one region of the tree.

- **Coverage is drawn from the tree:** one or more anchor people + "their descendants and those descendants' partners" (optional depth), plus manual includes/excludes. Coverage is materialized (`PersonCircle`) and recomputed whenever approved genealogy changes. A person may be covered by several circles (e.g. someone who married in). Access is the union of those circles.
- **Membership is explicit, never inferred from genealogy** (SPEC §11). A member joins a circle through an invitation that names it, or a steward approves their request to join.
- **Stewards** (one or more per circle) can:
  - invite or approve members into the circle
  - adjust living-person privacy within their coverage (within the limits below)
  - see full details of covered living people
  - handle removal and correction requests for those people
  - in a later slice, act as *scoped reviewers* for genealogy proposals touching their coverage (the "delegated reviewer scopes" in SPEC §48).
- **Living people covered by no circle** get the most conservative treatment: details are visible only to themself, reviewers and admins.
- **Branches stay organizational** (SPEC §20). A circle can be *created from* a branch definition for convenience, but it is a separate record with its own membership.

### 3. Self-management

A member linked to their own Person record may tighten their own details (e.g. "only me and stewards") or loosen them ("all members"). They can't publish themselves publicly without publisher review. Genealogy facts still go through review.

### 4. Scrapbook content

Visibility values: `members` (all), `circle:<id>`, `restricted` (author, people it's about, stewards, reviewers, admins).

- Default for new items: `members`.
- Items tagged with a **living minor** are automatically narrowed to the covering circle(s), and the uploader is told why.
- A photo's visibility is the **most restrictive** of its own setting and the rules of the people tagged in it.

### 5. Children and the law (design constraints, not legal advice)

- **No accounts for anyone under 18** in v1. This avoids COPPA (US, under-13 users) and similar age-of-consent rules for online services.
- Data *about* minors is collected by adult relatives. We minimize it: the minor tier above, no public exposure, and exclusion from exports and books unless the requester is a parent/guardian or steward and picks the living-relative mode.
- If any relatives live in the EU/UK, GDPR/UK GDPR applies to living people's data. To support that we provide: a removal/correction request flow, a recorded consent before publishing anything identifying a living person, and per-person data export. The owner should get a lawyer to review these points before inviting relatives outside the US.
- When a minor turns 18, stewards are notified and adult-tier defaults apply.

### 6. How this scales

- **Small trusted family (v1 default deployment):** one circle, "Our Family", anchored broadly, with every member in it. The experience is "everyone in the family can see everyone", with minors still protected.
- **Growth:** when a spouse's family or a distant branch joins, an admin creates a new circle anchored on their part of the tree and appoints a steward from that family. The shared historical archive stays fully connected. Only living details are partitioned.
- **Performance:** visibility checks are indexed joins (`PersonCircle` ⋈ `CircleMembership`). There are no graph traversals at read time.

### 7. Future: circle groups, reunions and circle email (owner request, backlog)

Stewards will be able to define **groups inside a circle**: a reunion committee, the descendants of one grandparent, or any hand-picked set of circle members. A group never grants access beyond what circle membership already allows. It's for coordination, not privacy.

Stewards can **organize a reunion** for a circle or group (date, place, RSVP, shared notes) and **email its members**. Emails respect each member's notification preferences and include an unsubscribe link. They are rate-limited and recorded in the audit history, and they never include private details about third parties. This builds on the circle membership model above, so no schema rework is expected.

## Delivery

- **Slice 1:** the policy and schema are circle-aware (`Circle`, `CircleMembership`, `PersonCircle`, tiers, redaction presenters). The minimal and standard datasets ship with **two circles** so the boundaries can be tested and demonstrated.
- **Slice 4:** circle and steward management screens, join requests, invitations naming a circle, removal requests.
- **Later:** steward-scoped genealogy review, self-service privacy preferences.

## Alternatives rejected

- **Relationship-distance access** ("within 3rd cousin can see"): this would make genealogy connectivity grant access (forbidden by SPEC §11). It is also expensive to compute and surprising to users.
- **Branch membership as a security boundary:** forbidden by SPEC §20, and branches overlap by design.
- **Per-record ACLs everywhere:** flexible but unmanageable for non-technical stewards.
