# ADR-0006: Same-page updates without full reloads

Status: accepted (2026-11-29)

## Context

Most interactions in EveryBranch are ordinary HTML forms and links that come back to the page
the person is on: searching for a relative, filtering a list, "Add", "Remove", "Approve",
choosing a person in the circle or branch editors, queuing a print. Each one reloaded the whole
page, which put the reader back at the top (the owner noticed this on the circle editor and the
print page), and on the print page an automatic five-second refresh also wiped half-filled
forms. Restoring the scroll position after a reload was tried first; it still visibly jumped.

The proposal planned to vendor htmx for this. It was never added, and our strict Content
Security Policy (`script-src 'self'`, no inline scripts) and "works without JavaScript" rule
mean only a small part of htmx would be used.

## Decision

A small first-party script, `static/js/page-swap.js`, loaded on every page:

- When a form or link targets the **same path** as the current page, it is fetched in the
  background (GET or POST, including file uploads and the button that was pressed) and only
  `<main id="main">` is replaced. The header, sidebar and scroll position stay put; focus
  returns to the control that was used; GET changes update the address bar (Back works).
- When the result is a **different page** (e.g. "Save" returns to a list), the browser
  navigates normally — or, after a POST, shows the page it was redirected to without
  re-submitting.
- If the new page needs a script that isn't loaded, or anything unexpected happens, it falls
  back to normal behaviour. Without JavaScript nothing changes: plain forms and links.
- Pages that manage their own updates opt out with `data-full-reload` on `<main>` (the family
  tree, via `{% block main_attrs %}`); individual forms/links can opt out the same way, and
  `data-scroll-top` (pagination) shows the top of the updated content.
- Page-level behaviour is delegated or listens for the `everybranch:updated` event, so it
  keeps working on swapped content (copy buttons, print status polling).
- Long-running work (prints) is polled for just the status list, not by reloading the page.

Editors that combine typing with picking people (circles, branches, access requests) use a
single form whose "Find", "Add", "Remove" buttons re-show it with everything typed so far.

## Consequences

- No third-party JavaScript and no CSP exceptions; ~150 lines we own and can test.
- Server code is unchanged: views still return whole pages and redirect after POST.
- New page scripts must be idempotent / event-driven, or the page must opt out.
- Browser tests (`make e2e`) cover the in-place flows.
