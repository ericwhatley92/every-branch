# Accessibility (WCAG 2.2 AA target)

EveryBranch is for every generation, including relatives using screen readers, magnification,
or only a keyboard. This page records what's automated and what still needs a person.

The public accessibility statement is `everybranch/home/templates/home/accessibility.html`
(`/accessibility/`). Update its "Known problems" list and `POLICIES_UPDATED` in
`everybranch/home/views.py` whenever this page changes.

## Automated (`everybranch/core/tests/test_accessibility.py`)

Run against public, member and Editor's Desk pages, the life page and all three tree views:

- `<html lang>` set; every page has a non-empty `<title>` and exactly one `<h1>`
- a "Skip to main content" link
- every form control has a label (or `aria-label`)
- every link and button has an accessible name
- every image has `alt` (empty for decorative images)
- no duplicate `id`s

## Built in

- 18px base font, Atkinson Hyperlegible-first font stack, colour contrast ≥ 4.5:1 for text.
- Visible focus outlines; the tree's selected person and keyboard focus are drawn in a distinct
  colour; the side panel and quick-add dialog take focus and close with Escape.
- The family tree is an SVG of real links with descriptive labels, and has a **list view** for
  screen-reader users and anyone who prefers reading.
- Uncertain relationships are dashed *and* labelled "unverified" — never colour alone.
- Pages work without JavaScript; JS only enhances (tree panel, in-place updates, zoom).
- Navigation collapses into a disclosure on small screens; nothing requires hover.

## Manual checklist before each release

- [ ] Keyboard only: sign in, find a person, open their tree, select a relative, add a parent,
      submit a story with a photo, review a contribution.
- [ ] Screen reader (NVDA + Firefox, VoiceOver + Safari): the same journey; the tree status
      message announces updates.
- [ ] 200% and 400% zoom: no horizontal scrolling except inside the tree diagram.
- [ ] Reduced motion and Windows high-contrast mode look correct.
- [ ] Printed PDFs: tagged headings, readable fonts, no information carried by colour alone.
