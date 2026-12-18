---
name: odoo-test-guideline
description: >-
  Decides whether an Odoo fix or feature needs a test, and at which level
  (Python, HOOT or tour; desktop or mobile). Use whenever a test is about to
  be written in any Odoo module, even if the user only says "add a test" or
  "write a regression test", and for "does this need a test", "tour, HOOT or
  Python" or "is this test worth it". For merging or removing existing tests,
  use odoo-test-pruning.
---

# Odoo test guideline

A test runs on every build for years. Write it when it catches a bug that nothing
else catches and that somebody would mind, at the cheapest level that can fail.

## Test or skip

Odoo's rule: a bug fix comes with a test that reproduces it when one is possible, and
an existing test counts only if it fails once the fix is undone. So a skip is an
exception, stated in one line ("No test: label only").

Fine to skip: text, labels, icons, SCSS, field order; a view tweak that only shows or
hides something (unless hiding it protects data: then test the Python rule); config
data, tooling, dead code; a race that cannot be reproduced reliably; a refactor that
keeps behaviour.

Never skip, however small the diff: access (groups, record rules, companies, portal,
`sudo`); money and quantities; dates across timezones, DST or periods; silent data
loss; shared code (ORM, mixins, widely used helpers); behaviour fixed before
(`git log -L` on the function shows an earlier `[FIX]`), and then test the input that
was missed too, not only the one reported.

## Level

Ask what can make the test fail.

- Server state, computes, constraints, access, reports, mail, cron: Python
  `TransactionCase`; onchanges and defaults through `Form`; a route through `HttpCase`
  with `url_open` or `make_jsonrpc_request`, no browser.
- What the client shows or computes against a mocked server: HOOT.
- A tour only when a real browser and a real server must meet: several pages, editor
  content saved, real assets or translations. Before writing one, split the bug into
  a server half (Python) and a client half (HOOT); if nothing is left, no tour. "Python
  checks the database after the tour" is not a reason on its own. Look for an
  existing HOOT test or tour that already covers the flow before adding one.

## Facts that are easy to get wrong

- **18.0+:** an untagged HOOT test runs in both the desktop and the mobile suite. Tag
  it `desktop` (or `mobile`; `headless` for a test with no UI, which the mobile
  run skips); leave it untagged only when the code branches on
  `isSmall` or touch and both sides matter. **17.0:** no HOOT, client tests are QUnit.
- **(≤19.0)** the default tag is `at_install`; **master** it is `post_install`.
- `subTest` does not roll back: rows that write must not depend on each other.
- `BaseCommon` creates records without the creation log or follower subscription,
  and **(≤19.0)** with tracking disabled; chatter and tracking behaviour belong in
  `test_mail` or a mail test class.
- ORM tests: **master** `test_base/tests/test_orm`, **19.0** `test_orm`, **(≤18.0)**
  `test_new_api`.
- Access bugs are usually tested in the `test_access_rights.py` of the module that
  owns the group; mixin bugs through a concrete model that uses the mixin.
- Setup dominates cost: reuse the class's records (a new company is the most
  expensive), build in `setUpClass`, give a single browser test its own `HttpCase`
  class, fix the clock when dates matter.

## Lookups go to a cheap model

Hand a search to a fast, low-effort read-only subagent (in Claude Code `Explore`, or a `haiku` subagent) only when subagents are available, you do
not know where the tests live, and the search spans several modules or many files.
Ask only for locations: "list file:line and test name of every test that calls
`_compute_delivery_status`, in odoo and enterprise". Not what each test asserts:
you read the two or three that matter yourself. When one or two greps answer it,
do them yourself; a handoff then costs more than it saves. Decisions (skip or test,
extend or add, the level) stay with the current model.

## Answer

Say the decision (skip, extend which test, or add where), the bug the test catches
("fails if ..."), the level and why nothing cheaper can fail, and what you checked
versus assumed. The numbers behind these rules: `references/evidence.md`.
