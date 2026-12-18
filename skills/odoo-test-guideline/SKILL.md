---
name: odoo-test-guideline
description: >-
  Decides what to do about a test in any Odoo module before it is written:
  extend an existing test (names the exact file, class and method), add a new
  one, or skip it, and at which level (Python, HOOT, tour; desktop or mobile).
  Also decides which existing tests can be merged, moved from tour to Python
  or HOOT, or removed to make the suite faster without losing protection, and
  challenges tests written by AI. Ships a script that finds the closest
  existing tests. Use whenever a fix or feature is about to get a test, even
  if the user only says "add a test" or "write a regression test", and for
  "does this need a test", "where does this test go", "tour, HOOT or Python",
  "is this test useful, too heavy or redundant", "can we drop or merge these
  tests", or any request for a faster test suite or runbot build.
---

# Odoo test guideline

A test earns its runtime when it would catch a bug that **nothing else
catches** and that **somebody would mind**. It runs on every build for years, so
question it now, while that is cheap.

This skill owns the decision. Afterwards:

| Next step | Owner |
| --- | --- |
| Failing test first, revert check | `odoo-senior-dev` §2 |
| Writing, running and triaging | your usual test workflow (`odoo-bin --test-tags`, `/web/tests`) |
| How a valid test is written | `odoo-guidelines` `guidelines/tests.md`; for HOOT, `odoo-web-guidelines` |

## 1. Name the bug

Finish this sentence with a production change: "This test fails if ___".

- Good: "if the discount is dropped when an upsell is confirmed".
- No test: "if the label changes", "if the ORM stops writing fields". If deleting
  the module's own code would not make the test fail, it tests the framework.

Every step below works from this sentence.

## 2. Test or skip

**The default for a bug fix is a test.** Odoo's own rule (`odoo-git`) is that a fix
comes with a test that reproduces the bug when one is possible. Skipping is the
exception: name which one applies.

Reasonable to skip:
- text, label, icon, spacing, SCSS, order of fields;
- a view or report tweak that only shows, hides or moves something, unless hiding it
  is what protects the data (then test the Python rule);
- configuration data, developer tooling, dead code removal;
- a race, browser quirk or outside service that cannot be reproduced reliably;
- a refactor or speed-up that keeps behaviour: existing tests are the proof;
- an existing test already fails without the fix. Run it to know; its name is not proof.

Do not skip, however small the diff (one to four changed lines is not a reason):
- who can read or write: groups, record rules, companies, portal, public routes, `sudo`;
- money and quantities: totals, rounding, signs, currency, UoM, stock, what is left to invoice;
- dates computed across timezones, DST, calendars or period limits;
- data lost, duplicated or overwritten without an error;
- shared code: the ORM, a mixin, a helper many modules call;
- something already fixed before. `git log --oneline -L :<function>:<file> origin/<branch>`:
  an earlier `[FIX]` for the same behaviour means it comes back. Then test the
  input that was missed, not only the one reported today.

Being rare is not enough to skip. Rare **and** harmless **and** visible is.

Say a skip in one line ("No test: label only"). Silence looks like forgetting.

## 3. Find the test that is already there

Nearly every fix that touches a test edits an existing file, so a new file needs a reason.

1. Search with the method, field and domain words of the diff:

   `python3 -I <skill>/scripts/find_test_home.py [module ...] --terms word,other_word --ref origin/<branch>`

   No module searches all of them. Add the modules that override the method. If a
   word has no hit, try a sibling method, the field, then the model.
2. Check the cases where the obvious file is wrong:

   | The fix is in | The test usually lives in |
   | --- | --- |
   | access or groups | `test_access_rights.py` (or similar) of the module that owns the group |
   | a mixin or abstract model | a module with a concrete model that shows the bug |
   | a mail override | `test_mail` or a mail test class (`BaseCommon` turns mail off) |
   | the ORM | **master:** `test_base/tests/test_orm`; **19.0:** `test_orm`; **(≤18.0)** `test_new_api` |
   | a base module lacking the needed records | the first module downstream that has them |
   | a bridge module's override | the bridge module itself |
   | an invoice or bill | the file of that move type (`in_invoice`, `out_refund`, ...) |

   Between two candidates, prefer the one that tests the sibling method, then the
   one with the lighter setup (`TransactionCase` over `HttpCase`).
3. Open the best two or three and compare **setup** and **action**, not names.

| What you find | Do |
| --- | --- |
| Same setup, same action, one more thing to check | add an assertion to that test |
| Same action, other values | add a `subTest` row; in HOOT, a `for` loop that puts the value in the test name |
| Same setup, other action | new method in that class |
| A test whose name claims this case but never reaches it | fix that test |
| Nothing shares the setup | new class or file in the module that owns the code |

Keep cases separate when:
- one case's writes change the next one's result. `subTest` does **not** roll back,
  so give each row its own records or use separate methods;
- the user, company, country, rounding direction, policy, or create-versus-write path
  is the point of the test;
- a failure would no longer say which behaviour broke.

## 4. Pick the cheapest level that can fail for your sentence

| What is wrong when it breaks | Level |
| --- | --- |
| A stored value, constraint, workflow, access, cron, mail, report data | Python, `TransactionCase` |
| An onchange, default or required field | Python, `Form` |
| A route's status, rights or returned data | Python, `HttpCase` with `url_open` / `make_jsonrpc_request`, no browser |
| What the client shows or computes: widget, dialog, view, POS screen | HOOT |
| The link between a real browser and a real server: several pages, saved editor content, real assets or translations | tour |

**Before accepting a tour**, split the bug: can Python prove the server half and HOOT
the client half? If what is left is nothing, do not write it. Look at what the tour
changes or reads:
- only what `create`, `write`, `Form` or a controller call would do: Python;
- only what is displayed, and Python asserts nothing afterwards: HOOT;
- state the client computes and the server stores (website editor, barcode, studio): keep the tour.

"Python checks the database after the tour" does not settle it: that state may exist only
because the client made it. If a tour is right, first try a step in a tour that already
goes there. Do not grow one tour with unrelated checks: a late failure hides its cause.

**Desktop or mobile (18.0+):** an untagged HOOT test runs twice, in the desktop and the
mobile suite. Tag it `desktop`, or `mobile` for mobile-only behaviour. Leave it untagged
only when the code under test branches on screen size or touch (`isSmall`, `hasTouch`)
and both sides matter.

**17.0:** no HOOT; client tests are QUnit. **(≤19.0)** the default test tag is
`at_install`, so tag `post_install` yourself when the test needs the other modules.

## 5. Keep it light

Cost is mostly setup and browser starts, not assertions.

- Reuse the records of the class or its `Common`. A new company is the most expensive one:
  reusing companies in 100 classes cut their run by 17% (odoo `c96ace390877`).
- Share in `setUpClass`; create only what the sentence of §1 needs.
- One method needs a route or a browser: give it its own `HttpCase` class, do not convert
  the whole class.
- HOOT: test a function or one component before mounting a view, and a view before the
  whole web client. A module that patches a widget tests only its own change.
- Fix the clock as soon as a date is involved. No demo data, no dependence on which other
  modules are installed.

## 6. Challenge every test before keeping it, AI-written ones first

Reject or rewrite it when:
- it stays green with the fix reverted;
- it computes the expected value with the code's own formula;
- it asserts nothing, or less than its name says;
- it repeats a neighbour with other names and numbers;
- it tests the framework (§1), or mocks the part that was broken;
- it is a tour for something a lower level can show.

One bug gets one test. With five, ask which bug only the fourth would catch.

## 7. Merge or remove existing tests

Read `references/removing-tests.md` before proposing any removal: it has the proof to give,
the pairs that look redundant but are not, and where time is really lost. In short:

1. Leads: `find_test_home.py <module> [...] --audit`. They are leads, not verdicts.
2. Every removal names the test that still covers it, `<file>::<test>`, and what that test asserts.
   Move missing assertions there first.
3. Prove it: break the protected production line and see the covering test fail.
4. No covering test: keep it, unless §2 says the behaviour needs none.

Planning, field service, helpdesk, timesheets or project enterprise: `references/services-scope.md`
lists where each behaviour is tested today and the candidates already checked.

## 8. Answer format

For one change, keep it this short:

```
Decision: skip | extend | add
Bug it catches: <the sentence of §1; for a skip, the exception of §2>
Where: <path::Class.method>            (extend or add)
Level: <Python | HOOT desktop/mobile/both | tour>, <why nothing cheaper can fail>
What to add: <the assertion, row or method, in one or two lines>
Checked: <read or run>; not checked: <what was not>
```

For a cleanup, a table: test, action (drop / merge into / move to Python or HOOT / tag / fix),
still covered by, risk, time saved. Write "not measured" unless a log or a run gave the
number, and never present an estimate as a measurement.

Why these rules, with the numbers and commits behind them: `references/evidence.md`. Read it
when someone disputes a rule.
