# EveryBranch — Application Vision, Requirements and Implementation Specification

> Source of truth for product intent. Supplied by the project owner on 2026-11-29.
> Architectural decisions that interpret this spec live in `docs/PROPOSAL.md` and `docs/adr/`.

## 1. Project Overview

EveryBranch is a collaborative family history, genealogy and historical preservation platform designed to help people discover, document, preserve and share the stories of their families across generations.

The application should feel like a living family book that everyone contributes to, rather than simply a genealogy database or a social networking website.

EveryBranch should combine:

- Interactive genealogy and family trees.
- Historical research and evidence management.
- Individual life histories and biographies.
- Family photographs and historical documents.
- Personal memories and stories.
- Family recipes and culinary traditions.
- Historical articles.
- Collaborative research.
- Printable family history books.
- Long-term digital preservation.

The initial deployment will be used by my extended family, but the application must not be architecturally restricted to a particular surname, founding ancestor, geographic region or family group.

Over time, EveryBranch could potentially grow into a platform connecting thousands or millions of people through interconnected family relationships.

**Guiding principle: Start with one family. Design for humanity.**

## 2. Brand Identity and Mission

**Application name:** EveryBranch

**Preferred domain:** everybranch.com, subject to acquisition.

**Working tagline:** Every branch belongs. Every life has a story.

**Mission:**

To preserve the stories, relationships, memories and traditions of generations past and present through a collaborative, ever-growing record of human history.

The platform should communicate that every family branch matters and that ordinary people's lives are worth remembering.

The application should balance two equally important purposes:

1. Maintaining an accurate, evidence-supported historical archive.
2. Encouraging meaningful family participation and community.

Neither purpose should completely dominate the other.

## 3. Technology Selection

The technology stack has intentionally not been selected.

Before implementation, recommend a practical technology stack based on:

- Development simplicity.
- Maintainability.
- Security.
- Local development experience.
- Genealogy and relationship modeling.
- Database capabilities.
- Search capabilities.
- Interactive tree visualization.
- PDF and document generation.
- File storage.
- Authentication and authorization.
- Future deployment flexibility.
- Long-term scalability.
- Infrastructure cost.
- Availability of mature libraries.

Prefer established, well-supported technologies over unnecessary novelty.

Consider whether a relational database is sufficient for modeling genealogy relationships before recommending a dedicated graph database.

Do not introduce microservices, distributed systems or complex infrastructure unless there is a demonstrated requirement.

A modular monolith is an acceptable and potentially preferable starting architecture.

Present the recommended stack, alternatives and major trade-offs before committing to implementation.

**Technology stack selections:**

- Frontend: TBD
- Backend: TBD
- Database: TBD
- Authentication: TBD
- File storage: TBD
- Search: TBD
- Tree visualization: TBD
- PDF generation: TBD
- Testing frameworks: TBD
- Production hosting: TBD

## 4. Initial Implementation Requirements

The initial release must be a fully functional, locally executable application.

It must not merely be a visual prototype.

Authentication, authorization, database persistence, contribution workflows, file uploads, publishing, search, genealogy navigation and other implemented functionality must actually work.

The application must be testable immediately using realistic fictional demonstration data and predefined user accounts.

Do not require production infrastructure or external services to run the initial application.

The initial local release should support the complete core user experience, including:

- Anonymous public browsing.
- Requesting access.
- Approving access requests.
- Receiving and accepting invitations.
- Signing in and signing out.
- Browsing private family information.
- Exploring the family tree.
- Creating contributions.
- Reviewing genealogy changes.
- Sharing photographs, memories and recipes.
- Publishing public content.
- Printing charts and recipes.
- Generating family history books.
- Managing accounts and permissions.
- Reviewing audit history.

Development may proceed incrementally, but each iteration should produce a working, testable application.

## 5. Design Philosophy and User Experience

EveryBranch should feel like a combination of:

- A family scrapbook.
- A historical archive.
- A family history book.
- A small digital museum.
- A collaborative research environment.

Avoid making it feel like enterprise administration software or a generic social media platform.

The visual identity should be warm, inviting, timeless and trustworthy.

Consider:

- Warm ivory or parchment-inspired backgrounds.
- Forest green or muted natural accent colors.
- Elegant, readable serif headings.
- Highly readable body typography.
- Historical photography.
- Generous whitespace.
- Subtle visual references to books, branches and family history.

These are suggested visual directions, not strict design requirements.

The application should be:

- Responsive across desktop, tablet and mobile.
- Accessible to older and less technically experienced users.
- Easy to navigate without training.
- Keyboard accessible.
- Compatible with screen readers.
- Designed with appropriate color contrast.
- Consistent in layout and interaction patterns.

Target WCAG 2.2 AA accessibility where practical.

Prioritize clear language over technical terminology.

A person should be able to contribute meaningful family history without understanding genealogy research, database relationships or evidence classification.

Do not prioritize engagement metrics, addictive design or social media-style interaction.

Avoid introducing follower counts, popularity rankings, algorithmic feeds or unrelated status updates.

## 6. Application Areas

The application should have three primary areas.

### 6.1 Public Website

Accessible without authentication.

Suggested navigation:

- Home
- Our History
- Stories
- Family Kitchen
- About EveryBranch
- Request Access
- Sign In

### 6.2 Private Member Area

Accessible to approved members.

Suggested navigation:

- Family Dashboard
- Family Tree
- People Directory
- Our Branches
- Family Album
- Life Stories
- Family Kitchen
- Family Mysteries
- Add to Our Book
- My Contributions
- Print and Export
- Account Settings

### 6.3 Administration and Editorial Area

Accessible based on assigned permissions.

Suggested navigation:

- Editor's Desk
- Genealogy Review Queue
- Publication Review Queue
- Access Requests
- Invitations
- Member Management
- Role Management
- Content Moderation
- Audit History
- Archive Management
- Application Settings

Navigation should remain intuitive even as the application grows.

## 7. Public Homepage

The public homepage should introduce EveryBranch and provide an engaging entry point into publicly approved historical content.

Include:

- Brand identity and mission.
- A welcoming hero section.
- A short introduction to the participating families and their history.
- Selected historical milestones.
- Featured stories.
- Featured recipes.
- Featured historical photographs.
- Recently published articles.
- Invitations to explore the available history.
- A clear request-access option.
- Sign-in functionality.

The homepage must not be permanently centered around one founding surname or family.

As additional families participate, it should accommodate stories and historical content from multiple branches.

Public content must be explicitly approved for publication.

Private genealogy information must not be automatically exposed on the public homepage.

## 8. Public Historical Articles

Support independently publishable historical articles with permanent, shareable URLs.

Articles may cover:

- Individual ancestors.
- Family branches.
- Historical events.
- Family reunions.
- Ancestral homes.
- Cemeteries.
- Churches.
- Farms and businesses.
- Migration history.
- Military service.
- Family traditions.
- Significant accomplishments.
- Local history.
- Cultural heritage.

Articles should support:

- Title.
- URL slug.
- Summary.
- Rich-text content.
- Featured image.
- Additional photographs.
- Author attribution.
- Publication date.
- Revision history.
- Categories and tags.
- Associated people.
- Associated branches.
- Associated locations.
- Historical sources.
- Related articles.
- Publication status.

Public articles should have appropriate page metadata and social sharing previews.

Articles must not expose private information merely because they reference private person records.

Public publication should use explicitly approved content and references.

## 9. User Registration and Access Management

The initial application should use an invitation-based membership model.

Anonymous visitors may submit an access request.

The access request form should collect:

- Name.
- Email address.
- Explanation of their family connection.
- Known relatives or branches, if applicable.
- Optional additional information.

Administrators should be able to:

- Review requests.
- Approve requests.
- Decline requests.
- Request additional information.
- Generate invitations.
- Resend invitations.
- Revoke invitations.
- View invitation status.
- Suspend or restore accounts.

Invitations should:

- Use secure, single-use tokens.
- Have configurable expiration dates.
- Be associated with the intended recipient.
- Allow the recipient to establish an account.
- Become invalid after acceptance, expiration or revocation.

Implement appropriate account lifecycle states.

Include functional local email capture for testing invitations and password recovery without requiring an external email provider.

Do not implement unrestricted public registration initially.

However, avoid designing the application in a way that prevents broader registration models in the future.

## 10. Users, People and Branches

Distinguish between the following concepts.

### User Account

An authenticated application identity with credentials, permissions and account settings.

### Person

An individual represented in the historical and genealogical archive.

A person may be living, deceased or of unknown living status.

A person does not necessarily have a user account.

### Branch

A named or curated collection of related people used for organization, browsing, historical articles and printable books.

A branch is not necessarily defined by a surname.

A person may belong to multiple branches.

Branches must not create artificial restrictions on genealogy relationships.

### Account-to-Person Association

A user account may be associated with a person record.

This association enables personalized genealogy navigation and future relationship calculations.

Users should not be able to arbitrarily claim another person's identity.

Provide a controlled process for establishing or changing this association.

## 11. Unlimited Interconnected Family Model

The application must support an interconnected family graph without a single required root person.

There should be no permanent central ancestor, founding surname or primary family.

For example:

- A cousin joins EveryBranch.
- Their spouse joins.
- The spouse contributes information about their own parents and grandparents.
- The spouse's siblings subsequently join.
- Those siblings contribute their own family relationships.

All of these people should be representable within the same interconnected historical archive.

Support:

- Multiple surnames.
- Multiple family branches.
- Overlapping branches.
- Disconnected research records.
- Connections established later.
- Multiple ancestral paths.
- Pedigree collapse.
- Blended families.
- Biological and non-biological relationships.

Avoid assuming that the genealogy structure is a simple hierarchical tree.

The underlying genealogy structure is a relationship graph, even if it is presented visually as a tree.

Genealogical connectivity must not automatically grant access to another person's private information.

## 12. Person Profiles

Each person should have a dedicated life page that serves as a central hub for their history.

Support:

### Identity

- Given names.
- Middle names.
- Surnames.
- Birth surnames.
- Maiden names.
- Married names.
- Alternate names.
- Nicknames.
- Preferred display name.
- Optional suffixes.
- Profile photograph.

### Life Information

- Birth date.
- Birthplace.
- Death date.
- Place of death.
- Living status.
- Burial location.
- Cemetery name.
- Cemetery section.
- Plot, lot or grave identifier.
- Optional burial coordinates.
- Biographical summary.
- Detailed biography.

### Relationships

- Parents.
- Children.
- Spouses and partners.
- Siblings.
- Half-siblings.
- Adoptive relationships.
- Step relationships.
- Other relevant family relationships.

### Associated Content

- Photographs.
- Historical documents.
- Personal memories.
- Recipes.
- Articles.
- Sources.
- Research questions.
- Life events.

### Additional Metadata

- Record creation date.
- Last modification date.
- Contributor attribution.
- Review status.
- Historical confidence.
- Privacy settings.
- Change history.

Avoid requiring every field to be completed.

Incomplete person records are valid and should be expected.

## 13. Life Events and Timelines

Support a flexible life-event model instead of requiring dedicated database fields for every possible historical event.

Examples include:

- Birth.
- Baptism.
- Marriage.
- Divorce.
- Adoption.
- Graduation.
- Military service.
- Employment.
- Retirement.
- Immigration.
- Migration.
- Residence.
- Business ownership.
- Significant achievements.
- Religious milestones.
- Death.
- Burial.

Life events may include:

- Event type.
- Title.
- Description.
- Date or approximate date.
- Location.
- Associated people.
- Photographs.
- Supporting sources.
- Confidence level.
- Visibility.

Person profiles should display a chronological life timeline.

Distinguish between reviewed historical facts and personal recollections when displaying timeline information.

## 14. Genealogy Relationship Modeling

Represent relationships as independently identifiable records.

Relationships should support:

- Biological parent-child relationships.
- Adoptive parent-child relationships.
- Step-parent relationships.
- Guardianship where appropriate.
- Marriage.
- Partnership.
- Former spouses or partners.
- Other meaningful family relationships.

Relationships may have:

- Start and end dates.
- Supporting sources.
- Confidence levels.
- Review status.
- Notes.
- Privacy restrictions.
- Change history.

Support multiple marriages and partners.

Do not assume every person has exactly two known parents or a single spouse.

Where possible, derive relationships such as siblings, grandparents and cousins from underlying relationship records rather than maintaining redundant data that can become inconsistent.

Validate genealogy integrity.

Prevent invalid relationships such as:

- A person being their own parent.
- A person being their own ancestor.
- Invalid cycles in ancestry relationships.
- Duplicate equivalent relationships.
- References to nonexistent people.

Potential historical inconsistencies should generate warnings rather than automatically rejecting legitimate unusual cases.

## 15. Historical Claims, Evidence and Confidence

This is a foundational requirement.

Do not model all historical information as unquestionable single-value fields.

Separate:

1. The person or relationship being described.
2. Historical claims about that person or relationship.
3. Evidence supporting or contradicting those claims.
4. Reviewer decisions about preferred interpretations.

For example, one document may indicate that an ancestor was born in 1882, while another indicates 1884.

Both claims should be preserved.

A reviewer may select one as the preferred displayed value while retaining the alternative and its supporting evidence.

Historical claims should support:

- Subject.
- Fact or relationship type.
- Claimed value.
- Supporting evidence.
- Contradictory evidence.
- Contributor.
- Research notes.
- Confidence.
- Review status.
- Preferred-value designation.
- Revision history.

Use a simple confidence classification:

- **Verified:** Strong evidence supports the conclusion.
- **Probable:** Credible evidence exists but is not conclusive.
- **Unverified:** Insufficient supporting evidence exists.
- **Disputed:** Conflicting evidence exists.

These labels represent research judgments, not mathematical certainty.

Avoid numerical confidence percentages.

Approval status and historical confidence must be independent.

A reviewer may approve the inclusion of an unverified claim in the archive without declaring that claim historically accurate.

Uncertain parent-child relationships should be visibly distinguished from established relationships.

Users should be able to inspect the evidence and reasoning behind a claim.

Unverified relationships should not silently appear as established ancestry in charts, relationship calculations or printed books.

## 16. Approximate and Historical Dates

Support dates that are not known precisely.

Examples:

- June 12, 1928.
- June 1928.
- 1928.
- Circa 1928.
- Before 1928.
- After 1928.
- Between 1925 and 1930.
- Unknown.

Preserve date precision and qualifiers.

Do not fabricate January 1 or another arbitrary date when only a year is known.

Dates should support meaningful chronological sorting and filtering without misrepresenting their precision.

## 17. Historical Sources and Evidence

Support reusable historical source records.

Examples:

- Birth certificates.
- Death certificates.
- Marriage certificates.
- Census records.
- Obituaries.
- Cemetery records.
- Headstone photographs.
- Family Bibles.
- Letters.
- Newspaper articles.
- Military records.
- Historical books.
- Online genealogy trees.
- Personal testimony.
- Oral histories.

Source records should support:

- Title.
- Source type.
- Author or issuing organization.
- Publication or creation date.
- URL.
- Citation information.
- Repository or archive.
- Page number or record identifier.
- Uploaded document.
- Transcription.
- Notes.
- Contributor.
- Date accessed.
- Visibility.
- Associated claims.

A single source may support multiple claims and people.

Preserve original source files whenever possible.

Clearly distinguish original records from transcriptions, interpretations and secondary sources.

## 18. Interactive Family Tree

Provide interactive genealogy visualization.

Do not attempt to render the entire interconnected family graph by default.

Instead, use a focal-person model.

Support:

- Ancestor view.
- Descendant view.
- Immediate family view.
- Configurable generation depth.
- Selecting a new focal person.
- Navigating to person profiles.
- Zooming and panning.
- Expanding and collapsing branches.
- Searching for a person.
- Clearly identifying uncertain relationships.
- Handling multiple spouses.
- Handling blended and adoptive families.

The tree should remain usable on smaller screens.

Provide alternative directory or list-based navigation for accessibility.

Large trees should use bounded traversal and appropriate rendering strategies.

Do not load the entire genealogy database into the browser merely to display a small portion of the tree.

## 19. People Directory and Search

Provide a searchable people directory.

Support searching by:

- Given name.
- Surname.
- Maiden name.
- Married name.
- Nickname.
- Alternate name.
- Birth year.
- Death year.
- Location.
- Branch.
- Living status, where authorized.

Support useful filtering and sorting.

Provide global search across authorized:

- People.
- Articles.
- Stories.
- Memories.
- Recipes.
- Photographs.
- Documents.
- Historical sources.
- Locations.
- Branches.

Search results must respect authorization and privacy.

Do not expose restricted information through result snippets, autocomplete, counts or metadata.

## 20. Branch Management

Allow authorized users to create named family branches.

Branches may be defined through:

- A selected ancestor and their descendants.
- A selected person and their ancestors.
- A curated collection of related people.
- Other appropriate relationship-based groupings.

Support:

- Branch name.
- Description.
- Representative photograph.
- Historical summary.
- Associated people.
- Associated stories.
- Associated recipes.
- Associated documents.
- Branch-specific printing.

People may appear in multiple branches.

Branches are organizational constructs, not ownership boundaries.

Do not automatically use branch membership as a security boundary.

## 21. Collaborative Contribution Model

The application should support two complementary collaboration layers.

### Historical Record

Reviewed before becoming part of the authoritative genealogy record.

Examples:

- New person records.
- Names and identity changes.
- Birth and death information.
- Family relationships.
- Burial information.
- Historical life events.
- Preferred historical claims.
- Official biographical changes.

### Family Scrapbook

Immediately available to authorized family members after submission, subject to moderation and privacy controls.

Examples:

- Personal memories.
- Family stories.
- Photographs.
- Recipes.
- Family traditions.
- Comments.

A personal memory may contain historical information, but it must not automatically change the reviewed genealogy record.

A reviewer may use a personal memory as evidence supporting a historical claim.

Public publication of scrapbook content always requires separate approval.

## 22. Contribution Center

Provide an inviting contribution interface called **Add to Our Book** or similar.

Allow members to:

- Add a photograph.
- Add a recipe.
- Tell a story.
- Share a memory.
- Add a relative.
- Suggest a correction.
- Add a historical source.
- Suggest a relationship.
- Contribute information to a research question.

Users should not need to understand the underlying data model.

Use contextual forms and clear language.

Allow optional attachments and supporting explanations.

Provide helpful validation without making incomplete historical knowledge difficult to submit.

Members should be able to view their contribution history and current status.

## 23. Genealogy Review Workflow

Genealogy changes must not directly overwrite the authoritative record.

Members should submit proposed changes.

Each proposal should record:

- Submitter.
- Submission date.
- Affected person or relationship.
- Existing value.
- Proposed value.
- Reason for the change.
- Supporting evidence.
- Related discussion.
- Review status.

Reviewers should be able to:

- Inspect proposed changes.
- Compare existing and proposed values.
- Review supporting evidence.
- Approve individual changes.
- Reject individual changes.
- Request additional information.
- Record an alternative or disputed claim.
- Set historical confidence.
- Select a preferred claim.
- Provide review notes.

Support contribution states such as:

- Draft.
- Submitted.
- Under review.
- Needs information.
- Approved.
- Partially approved.
- Rejected.
- Withdrawn.

A submission containing multiple proposed changes should support partial approval.

Approved changes should be applied transactionally and recorded in the audit history.

Detect stale or conflicting proposals when the underlying record has changed since submission.

Do not silently overwrite more recent changes.

Provide a mechanism for correcting or reversing erroneous approvals while preserving historical audit information.

## 24. Family Album and Document Archive

Allow authorized members to upload photographs and historical documents.

Support:

- Original file preservation.
- Display thumbnails.
- Captions.
- Approximate dates.
- Locations.
- Associated people.
- Associated branches.
- Photographer or creator attribution.
- Contributor attribution.
- Historical context.
- Tags.
- Visibility.
- Comments.

Photographs may contain multiple people.

Allow unidentified or partially identified photographs.

Users should be able to contribute information about who appears in a photograph.

Unidentified photographs are still valuable and should not require complete metadata.

Support common image and document formats.

Implement secure file validation, storage and access controls.

Prevent unauthorized access through direct file URLs.

Do not expose sensitive embedded metadata, such as location information, through publicly served images.

Provide appropriate moderation and reporting functionality.

## 25. Personal Memories and Stories

Allow members to share memories about:

- Individual relatives.
- Childhood experiences.
- Family traditions.
- Holidays.
- Family homes.
- Reunions.
- Significant life events.
- Everyday family life.

Memories should support:

- Title.
- Narrative.
- Author.
- Associated people.
- Associated branches.
- Approximate date or period.
- Photographs.
- Comments.
- Visibility.

Private memories should not require editorial approval before appearing to authorized members.

Public publication requires approval.

Clearly identify personal recollections as such.

Do not present personal recollections as independently verified historical facts.

## 26. Family Recipe Book

Create a dedicated recipe area, potentially called **Family Kitchen**.

Recipes should support:

- Recipe title.
- Description.
- Story behind the recipe.
- Original source or credited relative.
- Contributor.
- Ingredients.
- Instructions.
- Preparation time.
- Cooking time.
- Serving size or yield.
- Categories.
- Tags.
- Photographs.
- Original handwritten recipe card.
- Notes and variations.
- Associated people.
- Associated branches.
- Visibility.
- Publication status.

Distinguish between the person submitting the recipe and the person from whom the recipe originated.

Private recipes should be immediately available to authorized members.

Public recipes require separate publication approval.

Published recipes should have permanent, shareable URLs.

Provide a clean print-friendly recipe layout.

Support preservation of original recipes even when measurements are informal or incomplete.

Eventually support generation of a standalone family cookbook.

## 27. Family Mysteries and Research Questions

Provide a way to record unresolved historical questions.

Examples:

- Who were this person's parents?
- Where was this ancestor buried?
- Who appears in this photograph?
- When did this family move to another state?
- Which of two conflicting birth dates is correct?

Research questions should support:

- Title.
- Description.
- Associated people.
- Associated branches.
- Existing evidence.
- Proposed explanations.
- Comments.
- Contributor attribution.
- Status.
- Resolution notes.

Suggested statuses:

- Open.
- Research in progress.
- Awaiting information.
- Resolved.
- Inconclusive.

Allow members to contribute information and supporting evidence.

Resolved research questions should remain available as part of the historical record.

## 28. Member Dashboard

The authenticated homepage should encourage discovery and participation.

Do not make the full family tree the default landing page.

Include:

- Personalized welcome.
- Explore my family.
- Quick contribution actions.
- Recently added stories.
- Recently added photographs.
- Recently added recipes.
- Recently approved historical discoveries.
- Open research questions.
- Relevant contribution status updates.
- Recently published articles.

Consider calling the activity area **Recently Added to Our Book** rather than a news feed.

Only display information the current member is authorized to access.

Avoid overwhelming users with administrative details.

## 29. Roles and Permissions

Implement additive role-based access control.

A user may hold multiple roles.

Initial roles should include:

### Member

- Browse authorized private content.
- Explore the family tree.
- Submit genealogy contributions.
- Upload photographs.
- Share memories and stories.
- Submit recipes.
- Participate in research discussions.
- Generate authorized printable content.

### Genealogy Reviewer

- Review genealogy proposals.
- Approve or reject historical changes.
- Request additional information.
- Evaluate historical evidence.
- Manage preferred claims and confidence.
- Review relevant genealogy audit history.

### Publisher

- Review proposed public articles.
- Review proposed public recipes.
- Review public photographs and excerpts.
- Approve publication.
- Unpublish content.
- Manage public revisions.

### Administrator

- Manage access requests.
- Manage invitations.
- Manage users.
- Assign roles.
- Suspend accounts.
- Manage application configuration.
- Moderate content.
- Inspect authorized audit history.
- Perform authorized archive maintenance and exports.

Administrative privileges should not automatically imply every editorial permission unless the appropriate roles are assigned.

Implement authorization on the backend.

Frontend visibility is not a substitute for authorization.

Design permissions so future reviewer scopes, delegated administration and additional privacy boundaries can be introduced without rewriting the entire application.

Do not implement an unnecessarily complex enterprise permission management system in the first release.

## 30. Privacy and Living Relatives

Privacy is a foundational requirement.

The application may eventually contain information about people who do not personally know one another.

Being connected through genealogy must not automatically grant unrestricted access to private information.

Use visibility classifications such as:

- Public.
- Family or authorized members.
- Restricted.

For the initial family deployment, approved members may share a common family access scope, subject to individual content restrictions.

Do not hardcode the assumption that all authenticated users must always have access to all private records.

Living relatives should default to private visibility.

People whose living status is unknown should receive conservative privacy treatment.

Sensitive information about living people should have additional restrictions.

Examples include:

- Exact birth dates.
- Contact information.
- Residential addresses.
- Sensitive personal documents.
- Information concerning children.
- Sensitive biographical details.

Publishing identifying information about living people should require appropriate consent.

Support mechanisms for reporting, correcting or removing inappropriate information.

Consider future functionality allowing verified users to manage their own profile photographs, personal biographies and privacy preferences.

Changes to reviewed genealogy facts should continue to require appropriate review.

Privacy restrictions must apply consistently to:

- Person profiles.
- Family trees.
- Relationship calculations.
- Search results.
- Photographs.
- File downloads.
- APIs.
- Public pages.
- Notifications.
- Printable charts.
- Generated books.
- Archive exports.

Private information must not be exposed through hidden HTML, client-side data payloads, cached responses or predictable file URLs.

## 31. Public Publishing Workflow

Approval of historical information and approval for public publication must be separate decisions.

For example, a reviewer may approve an ancestor's birth date for the private archive without approving its publication on the public website.

Support publishing states such as:

- Private.
- Draft.
- Submitted for publication.
- Under review.
- Published.
- Rejected.
- Unpublished.
- Archived.

Publishers should be able to review:

- Proposed public content.
- Associated images.
- Referenced people.
- Privacy concerns.
- Changes since the previous published version.

Public content should use approved publication versions.

Editing private source material must not automatically expose new information through an existing public article.

Provide appropriate publication revision history.

Support unpublishing content.

Ensure unpublishing prevents further access through the application, while acknowledging that previously downloaded or externally cached content may remain outside application control.

## 32. Comments and Moderation

Support comments where they contribute meaningful historical or family context.

Appropriate locations include:

- Photographs.
- Memories.
- Stories.
- Recipes.
- Research questions.
- Contributions.

Support:

- Author attribution.
- Timestamps.
- Editing.
- Moderation.
- Reporting inappropriate content.
- Removal or hiding of inappropriate content.

Avoid building a general-purpose social network.

Private messaging, likes, follower systems and unrelated social features are not initial requirements.

## 33. Audit History and Revision Management

Maintain a meaningful history of important application actions.

Record:

- Actor.
- Timestamp.
- Action.
- Affected entity.
- Previous value.
- New value.
- Reason for change.
- Associated contribution.
- Review decision.
- Publication decision.

Audit relevant actions such as:

- Genealogy changes.
- Relationship changes.
- Reviewer approvals and rejections.
- Publication and unpublication.
- Privacy changes.
- Account approvals.
- Role assignments.
- Account suspension.
- Archive exports.
- Administrative changes.

Audit history should not be editable by ordinary users.

Avoid recording passwords, authentication tokens or unnecessary sensitive information in audit logs.

Provide authorized users with a human-readable change history.

Historical corrections should preserve prior decisions and evidence where appropriate.

## 34. Duplicate People and Record Integrity

Support the possibility that multiple contributors independently create records for the same person.

Initially provide:

- Duplicate warnings.
- Search for existing people during person creation.
- Potential matching records.
- Manual review.

Eventually provide a controlled merge workflow that preserves:

- Relationships.
- Historical claims.
- Sources.
- Photographs.
- Stories.
- Recipes.
- Contributor attribution.
- Audit history.

Do not automatically merge people based solely on similar names or dates.

Maintain stable identifiers for person records.

## 35. Printing and Family History Books

Printable historical preservation is a major feature of EveryBranch.

Do not assume that an entire interconnected genealogy can be printed as one conventional tree.

The system should support multiple print formats.

### Individual Pedigree Charts

Show a focal person and a limited number of ancestor generations.

Use readable text and standard letter-size pages.

Provide continuation references for additional generations.

### Descendant and Branch Charts

Show a selected ancestor and their descendants.

Split large branches across multiple pages.

Include continuation references identifying where each branch continues.

### Family Group Sheets

Provide a printable summary of an individual, their spouse or partner, children and relevant historical information.

### Genealogical Registers

Provide text-based genealogical reports organized by generation.

Include numbered people, biographies, relationships and source references.

### Tiled Poster Charts

Eventually support large-format family trees divided across standard letter-size pages with overlap and alignment marks.

This is useful for family reunions and wall displays but is not the primary family book format.

## 36. Configurable Family Book Generator

Provide a way to generate a personalized family history PDF.

A user should be able to select:

- A starting person.
- A named branch.
- Ancestors.
- Descendants.
- Both ancestors and descendants.
- Number of generations.
- Relevant content sections.
- Appropriate privacy settings.

Possible sections include:

- Cover page.
- Table of contents.
- Historical introduction.
- Family branch chapters.
- Pedigree charts.
- Descendant charts.
- Family group sheets.
- Person biographies.
- Life timelines.
- Photographs.
- Personal memories.
- Historical articles.
- Family recipes.
- Cemetery information.
- Historical sources.
- Research notes.
- Surname index.

The generated book should:

- Default to US Letter paper, 8.5 × 11 inches.
- Use readable typography.
- Support appropriate margins for home printing and binding.
- Include page numbers.
- Include cross-references between related sections.
- Avoid clipping text or diagrams.
- Paginate large charts intelligently.
- Include a surname index with page references.
- Include alternate and maiden names in the index where appropriate.
- Identify uncertain historical claims.
- Respect all applicable privacy restrictions.
- Include generation date and edition information.

Support selectable print privacy modes, subject to authorization:

- Publicly approved information only.
- Deceased relatives only, excluding restricted content.
- Permitted living-relative information.

The application should not generate unreadably small charts merely to fit more people onto a page.

Prefer logical branch pagination over arbitrary scaling.

Generated books should be preservable as dated historical snapshots.

The family should be able to generate different books from the same archive.

For example, two cousins may generate books containing different ancestral branches.

## 37. Data Export and Long-Term Preservation

EveryBranch should be designed as an archive that can outlive its original developer.

The website must not become the only means of accessing preserved family history.

Support authorized export of:

- People.
- Relationships.
- Historical claims.
- Sources.
- Life events.
- Articles.
- Memories.
- Recipes.
- Original photographs.
- Historical documents.
- Relevant metadata.

Use documented, portable formats.

Provide a full archive export with a manifest describing its contents.

Preserve original media and relevant associations.

Consider GEDCOM import and export for interoperability with other genealogy applications.

Recognize that GEDCOM may not represent every EveryBranch-specific feature.

Maintain a separate comprehensive export format that preserves application-specific information.

Document backup and restoration procedures.

Support transferring administration to future maintainers.

Avoid unnecessary dependence on proprietary services.

## 38. Local-First Development Environment

The initial application must run locally without requiring:

- Cloud hosting.
- Hosted databases.
- External authentication providers.
- External email providers.
- Paid services.
- External API keys.
- Internet connectivity during normal application operation after dependencies have been installed.

Provide:

- Local persistent database.
- Local authentication.
- Functional session management.
- Local file storage.
- Local search.
- Local PDF generation.
- Local email capture.
- Functional invitation links.
- Environment-based configuration.
- Database migrations.
- Automated database initialization.
- Seed data initialization.
- Repeatable application startup.
- Repeatable test execution.

Provide clear instructions for starting the application from a clean repository checkout.

Prefer a simple startup process with minimal manual configuration.

Persist data across application restarts.

Provide a documented mechanism for resetting demonstration data.

Separate environment-specific infrastructure concerns from core application logic so local services can later be replaced with production equivalents.

Do not create excessive abstraction layers for hypothetical future providers.

## 39. Fictional Demonstration Dataset

The initial application must include a realistic, coherent fictional family dataset.

Do not use actual personal family information as demonstration data.

The dataset should resemble an archive that has already been operating for several months or years.

Suggested standard dataset:

- At least 150 people.
- Approximately seven generations.
- At least eight interconnected family branches.
- Multiple surnames.
- Approximately 60 photographs.
- Approximately 25 recipes.
- Approximately 30 stories and articles.
- At least 100 historical source records.
- Approximately 20 pending genealogy contributions.
- Approximately 10 research mysteries.
- Multiple user accounts.
- Historical audit records.
- Public and private content.

These quantities are suggested targets and may be adjusted to produce a better demonstration experience.

The fictional dataset should be narratively consistent.

A fictional grandmother who appears in the genealogy should also potentially appear in photographs, stories, recipes and historical records.

Generate realistic fictional source material, including:

- Obituaries.
- Census-style records.
- Marriage records.
- Birth records.
- Death records.
- Cemetery records.
- Family Bible entries.
- Handwritten recipe cards.
- Historical letters.

Clearly identify all demonstration material as fictional.

Include actual locally stored demonstration images and documents or clearly labeled synthetic substitutes.

Do not rely on broken placeholder URLs or remote image services.

## 40. Genealogy Demonstration Edge Cases

Seed the application with deliberate examples of:

- Multiple marriages.
- Former spouses.
- Half-siblings.
- Adopted children.
- Stepchildren.
- Blended families.
- Unknown parents.
- Conflicting birth dates.
- Conflicting historical records.
- Unverified parent-child relationships.
- Maiden names.
- Alternate names.
- Nicknames.
- Different people with identical names.
- Potential duplicate records.
- Pedigree collapse.
- Multiple relationship paths.
- Living adults.
- Living children.
- Unknown living status.
- Approximate historical dates.
- Disconnected research records.
- Large families with many children.
- Spouses contributing their own ancestral branches.
- Restricted photographs.
- Restricted historical documents.
- Private information referenced by public content.
- Unidentified photographs.
- Partially identified photographs.

Include rejected or pending invalid relationship proposals for testing validation.

Do not insert invalid genealogy relationships into the approved graph merely to demonstrate validation.

## 41. Seeded User Accounts

Provide predefined local test accounts.

Suggested accounts:

| Account | Email | Roles or Status |
|---|---|---|
| System Administrator | admin@example.test | Admin, Reviewer, Publisher, Member |
| Family Historian | historian@example.test | Reviewer, Member |
| Family Editor | editor@example.test | Publisher, Member |
| Active Contributor | contributor@example.test | Member |
| Casual Relative | relative@example.test | Member |
| New Applicant | applicant@example.test | Pending access request |
| Invited Relative | invited@example.test | Invitation pending |
| Suspended Member | suspended@example.test | Suspended |

Include additional accounts if needed to test permission combinations and privacy boundaries.

Associate appropriate active accounts with different people in the demonstration genealogy.

Provide documented development-only credentials.

Ensure seeded credentials cannot be used in production.

Support testing the real authentication workflow, not just account impersonation.

## 42. Development-Only Testing Utilities

Consider a local development toolbar or dedicated development page.

Suggested functionality:

- Switch between seeded user accounts.
- Return to anonymous browsing.
- View the local email inbox.
- Inspect generated invitations.
- Reset demonstration data.
- Select demonstration datasets.
- Inspect application state.
- Access relevant debugging information.

Development account switching must not replace functional authentication testing.

Development-only utilities and authentication bypasses must be unavailable in production.

Prefer excluding development bypass functionality from production builds entirely.

Destructive reset operations must be clearly labeled and restricted to demonstration environments.

## 43. Seeded Workflow States

Populate all important workflow states.

Include:

- Pending access requests.
- Approved access requests.
- Declined access requests.
- Active invitations.
- Accepted invitations.
- Expired invitations.
- Revoked invitations.
- Pending genealogy changes.
- Approved genealogy changes.
- Rejected genealogy changes.
- Partially approved contributions.
- Contributions awaiting additional information.
- Disputed historical claims.
- Draft articles.
- Articles awaiting publication.
- Published articles.
- Unpublished articles.
- Private recipes.
- Recipes awaiting publication.
- Published recipes.
- Identified photographs.
- Unidentified photographs.
- Active accounts.
- Suspended accounts.
- Open moderation reports.
- Resolved moderation reports.
- Previously generated family book examples.
- Historical audit records.

Do not seed an application where every workflow has already been completed.

Users should be able to immediately test meaningful review and administration scenarios.

## 44. Demonstration Dataset Profiles

Support deterministic and reproducible seed data.

Consider the following dataset profiles:

| Dataset | Approximate Size | Purpose |
|---|---:|---|
| Empty | 0 people | Initial setup and onboarding |
| Minimal | 15 people | Automated tests and basic functionality |
| Standard | 150+ people | Everyday development and demonstrations |
| Large | 5,000 people | Performance and visualization testing |
| Stress | 50,000+ people | Future scalability testing |

The standard dataset should be carefully curated and narratively consistent.

Larger datasets may be procedurally generated using deterministic random seeds.

Prioritize the minimal and standard datasets initially.

Introduce large and stress datasets as performance testing becomes relevant.

## 45. Security Requirements

Treat EveryBranch as an application containing sensitive personal information.

Implement appropriate security controls, including:

- Secure password hashing.
- Secure authentication.
- Session expiration and invalidation.
- Backend authorization enforcement.
- Least-privilege access.
- Input validation.
- Output encoding.
- Protection against injection attacks.
- Cross-site scripting protection.
- Cross-site request forgery protection where applicable.
- Secure invitation tokens.
- Secure password recovery.
- Authentication rate limiting.
- File upload validation.
- Secure file access.
- Protection against path traversal.
- Appropriate security headers.
- Safe error handling.
- Secret management.
- Dependency management.
- Audit logging.
- Privacy-aware caching.

Rich-text content must be sanitized appropriately.

Validate authorization at the object level to prevent unauthorized access to individual records.

Avoid exposing private information through APIs, logs or client-side state.

Use established security libraries rather than implementing custom cryptographic primitives.

Production-specific security requirements should be documented even if the initial release runs locally.

## 46. Automated Testing

Include meaningful automated tests from the beginning.

Support:

- Unit tests.
- Integration tests.
- End-to-end tests.
- Authorization tests.
- Genealogy integrity tests.
- Privacy tests.
- File access tests.
- PDF generation tests.
- Database migration tests.
- Seed data validation.
- Performance tests where appropriate.

Prioritize testing critical business logic rather than pursuing arbitrary code coverage percentages.

Tests should be repeatable and isolated.

Do not allow automated tests to modify real family records.

## 47. Acceptance Scenarios

At minimum, demonstrate the following working scenarios.

### Public Browsing

1. Anonymous visitor opens the homepage.
2. Visitor reads a public historical article.
3. Visitor opens and prints a published recipe.
4. Visitor cannot access private genealogy records.
5. Visitor cannot retrieve private files through direct URLs.

### Registration and Invitations

1. Visitor submits an access request.
2. Administrator reviews and approves the request.
3. Invitation is generated.
4. Invitation appears in the local email inbox.
5. Recipient accepts the invitation.
6. Recipient establishes an account.
7. Recipient signs in successfully.
8. Expired and revoked invitations cannot be accepted.

### Genealogy Collaboration

1. Member finds a relative.
2. Member proposes a birth date correction.
3. Member attaches supporting evidence.
4. Reviewer inspects existing and proposed information.
5. Reviewer requests additional information.
6. Member responds.
7. Reviewer approves the appropriate changes.
8. Person profile reflects the approved information.
9. Previous claims remain available where appropriate.
10. Audit history records the decision.

### Conflicting Evidence

1. Member submits a conflicting historical record.
2. Reviewer preserves both claims.
3. Reviewer identifies a preferred interpretation.
4. The profile displays the preferred value and appropriate confidence.
5. Users can inspect the alternative evidence.
6. Printed output identifies the uncertainty.

### Family Contributions

1. Member uploads a photograph.
2. Photograph becomes available to authorized members.
3. Another member identifies a person in the photograph.
4. Member submits a personal memory.
5. Member submits a recipe.
6. Private recipe is immediately available to authorized members.
7. Publisher approves a public version of the recipe.
8. Anonymous visitors can access the approved version.

### Privacy and Authorization

1. Ordinary member cannot approve genealogy changes.
2. Genealogy reviewer cannot publish public content without publisher permission.
3. Publisher cannot approve genealogy changes without reviewer permission.
4. Suspended account cannot access private content.
5. Restricted records are inaccessible to unauthorized members.
6. Private information is excluded from public search.
7. Private information is excluded from unauthorized exports.
8. Direct API requests cannot bypass authorization.
9. Changes to private content do not silently expose new information publicly.

### Family Tree

1. Member selects a focal person.
2. Member views ancestors.
3. Member views descendants.
4. Member changes generation depth.
5. Member navigates to another person.
6. Blended family relationships display correctly.
7. Uncertain relationships are visually distinguished.
8. Invalid ancestry cycles are rejected.

### Printing and Preservation

1. Member generates a pedigree chart.
2. Member generates a descendant branch chart.
3. Member prints a recipe.
4. Member generates a family history book.
5. Large charts paginate without unreadable scaling.
6. Surname index references correct pages.
7. Restricted information is excluded.
8. Authorized administrator exports the archive.
9. Exported data and media can be inspected independently of the application.

### Persistence and Reset

1. Member creates new content.
2. Application restarts.
3. New content remains available.
4. Development reset restores the original demonstration dataset.
5. Automated tests can reproduce their expected starting state.

## 48. Future Features

Design with reasonable extensibility for the following features, but do not allow them to delay the initial release unnecessarily.

### Personalized Relationship Calculator

Calculate how two people are related.

Examples:

- Maternal great-grandfather.
- Second cousin.
- Second cousin once removed.
- Related through marriage.

Display relationship paths and distinguish uncertain relationships.

### Oral Histories

Allow relatives to record audio or video interviews.

Support transcripts, associated people, historical context and preservation of original recordings.

### Memory Prompts

Encourage relatives to contribute through optional prompts.

Examples:

- What do you remember about your grandparents' home?
- What traditions did your family have?
- What was your first job?
- What recipe would you most like future generations to remember?

### Historical Maps

Display ancestral homes, cemeteries, churches, farms, migration routes and other historical locations.

### Historical Anniversaries

Display relevant events from family history on their anniversaries.

### Family Newsletter

Provide optional digests of newly contributed stories, photographs, recipes and historical discoveries.

### Family Cookbook Generator

Generate a dedicated printable cookbook from selected recipes.

### Advanced Photo Identification

Support collaborative identification of people in historical photographs.

### GEDCOM Interoperability

Import and export genealogy information using appropriate GEDCOM standards.

### Advanced Duplicate Resolution

Provide controlled merging and reconciliation of duplicate person records.

### Broader Community Access

Eventually support additional privacy scopes, delegated reviewer authority, larger communities and scalable membership models.

Do not implement global unrestricted access merely because the underlying genealogy graph is interconnected.

## 49. Development Priorities

Develop the application through functional vertical slices.

### Iteration 0 — Foundation

- Select technology stack.
- Establish repository structure.
- Configure local environment.
- Establish database migrations.
- Implement authentication and authorization foundations.
- Create demonstration seed data.
- Create predefined test accounts.
- Establish application shell.
- Establish automated testing foundations.

### Iteration 1 — Genealogy Archive

- Person profiles.
- People directory.
- Relationships.
- Interactive family tree.
- Historical claims.
- Sources.
- Approximate dates.
- Privacy enforcement.

### Iteration 2 — Genealogy Collaboration

- Contribution forms.
- Review queue.
- Evidence management.
- Approval workflows.
- Requests for information.
- Conflicting claims.
- Audit history.

### Iteration 3 — Family Scrapbook

- Photographs.
- Historical documents.
- Personal memories.
- Stories.
- Recipes.
- Comments.
- Research questions.
- Member dashboard.

### Iteration 4 — Public Website

- Public homepage.
- Historical articles.
- Public recipes.
- Publishing workflows.
- Public metadata.
- Shareable URLs.
- Public privacy enforcement.

### Iteration 5 — Membership and Administration

- Access requests.
- Invitations.
- Local email capture.
- Member management.
- Role management.
- Account lifecycle management.
- Moderation.
- Administrative interfaces.

### Iteration 6 — Printing and Preservation

- Printable recipes.
- Pedigree charts.
- Descendant charts.
- Family group sheets.
- Family history book generation.
- Surname indexes.
- Archive exports.
- Backup and restoration documentation.

### Iteration 7 — Hardening

- Accessibility improvements.
- Security testing.
- Performance testing.
- Larger demonstration datasets.
- Error handling.
- Documentation.
- Production deployment planning.

The initial local release should include the core functionality from these iterations.

Future features should be separately prioritized.

## 50. Architecture Guidelines

Favor:

- Clear separation of application concerns.
- Modular domain logic.
- Maintainable database schemas.
- Explicit authorization boundaries.
- Reusable components.
- Consistent validation.
- Stable identifiers.
- Database migrations.
- Transactional updates.
- Testable business logic.
- Clear error handling.
- Documented interfaces.

Consider logical modules for:

- Identity and access.
- Genealogy.
- People and relationships.
- Historical claims and evidence.
- Contributions and review.
- Content publishing.
- Media and documents.
- Recipes.
- Search.
- Printing and exports.
- Audit history.
- Administration.

Avoid:

- Premature microservices.
- Excessive abstractions.
- Hardcoded family-specific assumptions.
- Duplicated business logic.
- Hardcoded authorization rules scattered throughout the frontend.
- Production dependencies in local development.
- Fake functionality presented as completed features.
- Unnecessary external APIs.
- Artificial limits on family size.
- Unbounded graph traversal.
- Overly complex initial configuration.

## 51. Documentation Requirements

Maintain documentation alongside implementation.

Provide:

- README.
- Local setup instructions.
- Development commands.
- Seed data instructions.
- Test account credentials.
- Test execution instructions.
- Architecture overview.
- Database model documentation.
- Permission matrix.
- Genealogy relationship model.
- Historical claim and evidence model.
- Contribution workflow documentation.
- Publication workflow documentation.
- Privacy model documentation.
- File storage documentation.
- Backup and restoration instructions.
- Export format documentation.
- Production deployment considerations.
- Known limitations.
- Future development backlog.

Document important architectural decisions and their rationale.

Keep documentation updated as implementation progresses.

## 52. Definition of Done

A feature is not complete merely because its user interface exists.

A completed feature should include:

- Functional user interface.
- Functional backend behavior.
- Persistent data where applicable.
- Appropriate validation.
- Authorization enforcement.
- Privacy enforcement.
- Error handling.
- Relevant audit history.
- Demonstration data.
- Relevant automated tests.
- Documentation.

Avoid leaving core functionality as placeholder buttons, mock API responses, TODO comments or hardcoded frontend state.

If a feature is intentionally deferred, identify it clearly in the project backlog.

## 53. Instructions for Working With Me

I am a software developer and am comfortable reviewing technical architecture, implementation decisions and source code.

However, I want EveryBranch to be driven by its intended user experience and historical preservation goals rather than by a particular technology stack.

Before beginning implementation:

1. Review this specification.
2. Identify conflicting, ambiguous or missing requirements.
3. Distinguish foundational requirements from optional enhancements.
4. Recommend an appropriate technology stack and explain the trade-offs.
5. Propose the application architecture.
6. Propose the core domain and database model.
7. Describe the primary user journeys.
8. Propose the repository structure.
9. Define the local development and demonstration data strategy.
10. Produce a prioritized implementation plan.
11. Identify significant security, privacy and scalability considerations.
12. Ask only the questions whose answers materially affect architecture or implementation.

Do not silently make major product decisions.

For smaller implementation decisions, use reasonable defaults, document the assumptions and proceed.

Do not ask for clarification on every minor detail.

Once the initial architecture and implementation plan are agreed upon, begin development in working vertical slices.

Maintain a project specification and implementation checklist in the repository so future development sessions can continue without losing context.

If working in an existing repository, inspect its contents and instructions before modifying files.

Do not unnecessarily rewrite working functionality.

Run relevant tests after making changes and report actual results.

Do not claim functionality is complete or tests have passed unless verified.

## 54. Initial Requested Deliverable

For your first response, do not immediately generate the entire application.

Instead, provide:

1. Your understanding of EveryBranch and its intended experience.
2. A recommended technology stack with alternatives and rationale.
3. An architecture overview.
4. A proposed domain model and entity relationships.
5. A proposed authorization and privacy model.
6. A local development environment strategy.
7. A demonstration data and testing strategy.
8. A prioritized implementation roadmap.
9. Major risks and areas where the specification may be overcomplicated.
10. The small number of outstanding questions that should be resolved before implementation.

The goal is to establish a sound foundation and then build a complete, working local version of EveryBranch that can eventually be deployed for real family use.
