---
name: odoo-test-guideline
description: >-
  Decides whether an Odoo fix or feature needs a test, and at which level
  (Python, HOOT or tour). Use whenever a test is about to be written in any
  Odoo module, even if the user only says "add a test" or "write a regression
  test", and for "does this need a test", "tour, HOOT or Python" or "is this
  test worth it". To check written tests or find which can go, use
  odoo-test-check.
---

# Odoo test guideline

A test runs on every build for years. Write it when it catches a bug that nothing
else catches and that somebody would mind, at the cheapest level that can fail.

## Every fix comes with a test that fails without it

A bug fix comes with a test that reproduces the bug, and an existing test counts
only if it fails once the fix is undone. Extending that test beats adding a new one.

Why: a fix without a failing test can come back unnoticed, and a test that passes
either way only costs build time.

Exceptions, each stated in one line ("No test: label only"): text, labels, icons,
SCSS, field order; a view tweak that only shows or hides something (unless hiding it
protects data: then test the Python rule); config data, tooling, dead code; a race
that cannot be reproduced reliably; a refactor that keeps behaviour.

Never an exception, however small the diff: access (groups, record rules, companies,
portal, `sudo`); money and quantities; dates across timezones, DST or periods; silent
data loss; shared code (ORM, mixins, widely used helpers); behaviour fixed before
(an earlier `[FIX]` on the same function), and then test the input that was missed
too, not only the one reported.

## Test at the lowest level that can fail

Ask what can make the test fail, and pick the cheapest level that sees it:

- Server state, computes, constraints, access, reports, mail, cron: Python
  `TransactionCase`; onchanges and defaults through `Form`; a route through
  `HttpCase` with `url_open` or `make_jsonrpc_request`, no browser.
- What the client shows or computes against a mocked server: HOOT. **saas-17.2+:**
  an untagged HOOT test runs twice, in desktop and in mobile; tag it `desktop`,
  `mobile` or `headless` unless the code branches on `isSmall` or touch.
- A tour only when a real browser and a real server must meet: several pages,
  editor content saved, real assets or translations.

Why: a tour starts a browser and a server and is the slowest and flakiest level; a
HOOT test runs in milliseconds and fails on the exact component.

Before writing a tour, split the bug into a server half (Python) and a client half
(HOOT); if nothing is left, no tour. "Python checks the database after the tour" is
not a reason on its own. A HOOT test or tour that already walks the flow is extended,
not copied.

A new Python test goes into an existing class on the same base: a new class pays the
base's `setUpClass` again (2 to 5 s for the accounting commons). Build its records in
`setUpClass`, not `setUp`, and inherit the lightest common that has what it reads.

## Answer

The decision (skip, extend which test, or add where), the bug the test catches
("fails if ..."), and the level with why nothing cheaper can fail. Then run
`odoo-test-check` on what you wrote. The numbers behind these rules:
`references/evidence.md`.
