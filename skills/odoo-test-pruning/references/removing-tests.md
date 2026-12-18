# Merging and removing tests safely

1. [Order of work](#1-order-of-work)
2. [The proof each removal needs](#2-the-proof-each-removal-needs)
3. [Looks redundant, is not](#3-looks-redundant-is-not)
4. [Moving a tour down](#4-moving-a-tour-down)
5. [Good examples to copy](#5-good-examples-to-copy)

## 1. Order of work

Start where time is lost, not where tests are many. Removing fast Python tests one by one
saves little and loses the most protection.

1. **Setup:** companies, users, charts of accounts and payslips built per test or per class when a
   parent class already has them.
2. **Waiting:** sleeps, real timers in HOOT, browser starts for checks that need no browser.
3. **Runs nobody wanted:** untagged HOOT tests in the mobile suite, the same tour played twice,
   mobile re-runs of a class whose code does not care about the screen.
   **17.0:** a subclass also re-runs every inherited test. **18.0+:** only with
   `allow_inherited_tests_method = True`, which is then a deliberate choice: read why.
4. **Tours** that Python or HOOT can replace (`odoo-test-guideline`, Level).
5. **Duplicates and near-duplicates.**

Take durations from a runbot log or a timed run on a throwaway database. The number of tests
says nothing: one tour can cost as much as dozens of Python tests.

## 2. The proof each removal needs

- Name the covering test and what it asserts. "Same component" or "same flow" is not enough.
- Read the code under test for branches. A menu registered once can still check
  `["kanban", "list"].includes(viewType)`: dropping the kanban test leaves half of that
  unguarded. One test looping over both views is right.
- Compare what surrounds the body: class setup, decorators (`@users`, tags, frozen time), constants at
  the top of a `describe`. Identical bodies under different setups are different tests.
- Break the production line the removed test protected. The covering test must fail. Restore it.
- A test that does not do what its name says protects nothing. Fix it or drop it openly; never
  name it as the covering test.
- Check that each test fails where its name says. mrp `test_multicompany.py` `test_bom_2` is meant for a
  component of another company, but puts that company's template on the BoM header, so it likely fails on
  the header check that `test_bom_1` already covers. Neither is a duplicate: fix the second one.
- `git log -S<test_name>`: if it came with a `[FIX]`, the bug it was written for must still be covered.
- Never skip tests in bulk to get a refactor merged. The valuation rewrite of August 2025
  (odoo `08b62a4bbcc6`) did, and re-enabling them took 5 to 13 months and real code changes.
- Commit the cleanup apart from fixes, with the covered-by list in the body.

## 3. Looks redundant, is not

Each of these reaches different code even when 90% of the lines match:

| Differs by | Why both stay |
| --- | --- |
| company, or which record is in the other company | different `check_company` fields or rules |
| user or group | access is the subject |
| country | a different localization module answers |
| rounding sign or direction | different branch |
| invoice policy, valuation mode, costing method | different branch (may become `subTest` rows when nothing is written that leaks) |
| create versus write | different ORM entry point and overrides |
| order of two actions | different intermediate state |
| the same widget in a view with its own renderer, model or compiler | the wiring is per view: keep one small test per view, the details in one |
| patched by another module | only the patch's own effect belongs there |

## 4. Moving a tour down

Signs worth a look, from 70 tours read by one person (a hint, not a rule):
- the tour only checks and never clicks or types: 5 of 6 could go;
- at most three explicit steps and no Python assertion afterwards: 12 of 17 could go.

A poor sign: "Python asserts the database afterwards". Only 6 of 29 could go, because most
of that state came from the client.

| The tour | Becomes |
| --- | --- |
| only shows frontend behaviour, server not involved | HOOT |
| only creates data or checks server code | Python, calling the method or posting the same payload to the route |
| asserts in Python before the client finished saving (flaky) | one HOOT test (it sends the request) plus one Python test (what the server does with it) |
| replays an onboarding tour that `TestOnboardingTours` already plays (master) | nothing |
| goes to a page another tour already visits with the same setup | a step in that tour |

Cannot move: several real pages, login or payment redirects, real assets, translations loading,
website editor save and reload, the service worker.

## 5. Good examples to copy

| Commit (odoo) | What it shows |
| --- | --- |
| `c3091609f`, `5903b55d1d82` | mail tests removed, with the covering test named for each |
| `dbc9503ef` | missing assertions moved to the kept test, listed |
| `ee8a3437d` | pairs merged, except where the other mode takes another code path |
| `9fb1152cd1b0` | three tours that only checked the server, now Python |
| `2f6d34908d68` | flaky tour split into HOOT and Python |
| `36afc730ac69` | website tour to HOOT, covering tests listed |
| `c96ace390877` | companies reused from the parent fixtures: 1,126 tests, 30m35s to 25m24s |
| `7eea51e95` | three tests that sleep merged into one |
