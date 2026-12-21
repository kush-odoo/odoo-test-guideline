---
name: odoo-test-check
description: >-
  Checks new or edited Odoo tests against the rules models most often miss:
  untagged HOOT tests (saas-17.2+), assertionless Python tests, unconditional skips,
  HttpCase classes without browser/route calls, unnecessary tours, and explicit
  at_install where post_install is the default. Run on changed test files before committing or in review.
---

# Odoo test check

Run this on any new or edited test diff before committing or calling a task done:

```bash
python3 -I <skill>/scripts/check_changed_tests.py --repo <repo>
```

Pass `--base origin/<branch>` to check all commits on a branch, or `--files <path ...>` to check specific files directly.

## Rules checked

1. **Tag every HOOT test (saas-17.2+):** every `test(...)` must carry `desktop`, `mobile`, or `headless` via `test.tags(...)`, `describe.current.tags(...)`, or an enclosing `describe.tags(...)` block. Leave untagged only when `isSmall` or touch branches and both sides matter.
2. **No assertionless tests:** every Python `test_*` method must assert something (or explicitly expect no crash / `AccessError` with a clear docstring). Never cite an assertionless test as coverage.
3. **No unconditional skips:** do not leave `self.skipTest(...)` or `@unittest.skip` in new or edited tests.
4. **No browser-free `HttpCase`:** an `HttpCase` class must use `url_open`, `make_jsonrpc_request`, `start_tour`, or `browser_js`; otherwise use `TransactionCase`.
5. **No unnecessary tours:** a newly added `*/static/tests/tours/*.js` needs a reason why Python + HOOT cannot fail on the bug.
6. **Explicit `at_install` (saas-19.1+):** `post_install` is the default there; an explicit `at_install` is reported as a note to justify.
