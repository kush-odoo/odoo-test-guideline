---
name: odoo-test-check
description: >-
  Scripts that check Odoo tests without loading rules into context: lint the
  changed test files (untagged HOOT tests, assertionless Python tests,
  unconditional skips, HttpCase without a browser or route call, new tours,
  explicit at_install where post_install is the default), find the existing
  test closest to a behaviour, and list cleanup leads in a module (duplicate
  bodies, skips, no assertion). Use before committing tests, in review, when
  looking for where a test belongs, and when asked whether tests can be
  merged, dropped or retagged, or to speed up a module's tests.
---

# Odoo test check

`<skill>` is this skill's folder. Both scripts are read-only.

## Changed tests

```bash
python3 -I <skill>/scripts/check_changed_tests.py --repo <repo> [--base origin/<branch>] [--files <path ...>]
```

Without `--base` it checks the uncommitted diff. It reports:

1. **Untagged HOOT test (saas-17.2+):** an untagged test runs in desktop and in mobile.
   Tag it `desktop`, `mobile` or `headless` (`test.tags`, `describe.current.tags`, or
   the enclosing `describe.tags` block); untagged only when the code branches on
   `isSmall` or touch and both sides matter.
2. **No assertion:** a Python `test_*` that asserts nothing protects nothing; never
   cite it as coverage.
3. **Unconditional skip:** `skipTest` or `@unittest.skip` left in.
4. **`HttpCase` without `url_open`, `make_jsonrpc_request`, `start_tour` or
   `browser_js`:** use `TransactionCase`.
5. **New tour:** say why Python and HOOT cannot fail on the bug.
6. **Explicit `at_install` (saas-19.1+):** `post_install` is the default; justify it.

## Where a test belongs, and what can go

```bash
python3 -I <skill>/scripts/find_test_home.py [module ...] --terms word,other --ref origin/<branch>
python3 -I <skill>/scripts/find_test_home.py module [...] --audit --ref origin/<branch>
```

`--terms` ranks the existing tests that touch those methods and fields: the one to
extend is usually in the first few. `--audit` lists identical bodies, skips, tests
without assertion and untagged HOOT tests. Both give leads to read, not verdicts.

Two tests are redundant only if they set up and act the same way, one asserts a
subset of the other, and no code branch is reached by only one of them. A test whose
body does not do what its name says is fixed, not deleted. Remove a test only when you
can name the one that still fails once the protected line is broken.
