---
name: odoo-test-check
description: >-
  Scripts that check Odoo tests without loading rules into context: lint the
  changed test files (untagged HOOT tests, assertionless Python tests,
  unconditional skips, HttpCase without a browser or route call, new tours,
  explicit at_install where post_install is the default), find the existing
  test closest to a behaviour, and list cleanup leads in a module (duplicate
  bodies, skips, no assertion), and rank where a test run spends its time
  (setUpClass per class, shared bases, setups wasted on skipped tests). Use before committing tests, in review, when
  looking for where a test belongs, and when asked whether tests can be
  merged, dropped or retagged, or to speed up a module's tests.
---

# Odoo test check

`<skill>` is this skill's folder. The scripts are read-only; only the test run
that `test_timing.py --cmd` prints writes a database.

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

Where a module's test time goes (merge classes, lighten test data) needs a run:

```bash
python3 -I <skill>/scripts/test_timing.py --cmd module,other --db <fresh-db>   # prints the odoo-bin run
python3 -I <skill>/scripts/test_timing.py --log <run.log> --repo <odoo> <enterprise>
```

Give it every checkout whose tests the run covered (community modules too) and the
modules that build on the ones asked about. It lists, with an estimated saving:
records built in `setUp` (so before each test), small classes on a base another class
of the module already pays, classes whose tests all skip, classes that read a few
records of a heavy base, base records no test reads, the slowest tests (companies or
users created in them), and tests that make no query. `--draft` prints the write-up
skeleton (summary, target, why it is slow, changes by kind, how to check); read the
code behind each lead, drop the false ones, and replace each `<title>` and stub with
the change to make and what to check, in plain sentences.

Two tests are redundant only if they set up and act the same way, one asserts a
subset of the other, and no code branch is reached by only one of them. A test whose
body does not do what its name says is fixed, not deleted. Remove a test only when you
can name the one that still fails once the protected line is broken.
