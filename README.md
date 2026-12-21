# Odoo test guideline

Two paired agent skills for tests in any Odoo module, plus a checker. The pair
points only at each other; the checker stands alone. None needs another skill.

- `odoo-test-guideline`, before a test is written: does this fix need a test or
  is it one of the few stated exceptions; extend an existing test or add one;
  which level, Python (`TransactionCase`, `Form`, `HttpCase`), HOOT or a tour,
  and desktop or mobile tags.
- `odoo-test-pruning`, for existing tests: which can be merged, moved from a tour
  to Python or HOOT, retagged or removed, each removal naming the test that
  still covers it.
- `odoo-test-check`, before committing: a script that reads the changed test
  files and flags untagged HOOT tests (a `describe.tags` counts for the next
  block only), Python tests with no assertion, unconditional skips, `HttpCase`
  classes that never open a page or route, new tours, and `at_install` where `post_install` is the default (saas-19.1+).

Both hand wide code searches to the fastest, lowest-effort model (in Claude Code
the `Explore` agent or a `haiku` subagent) and keep the decisions on the current
model.

They sit next to Odoo's own skills (`odoo/skills` on master), whose
`odoo-guidelines` and `odoo-web-guidelines` say how to write a test well: base
classes, default tags, silent skips, query counts, cursor time, HOOT absence
checks and timers. These cover what those leave open: whether to test, at which
level, which test to extend, desktop and mobile tags, and what to remove. Install
both; where they meet (the default tag, `BaseCommon`) these defer to the official
ones.

Summary page with the numbers behind the rules:
<https://kush-odoo.github.io/odoo-test-guideline/artifact.html>
(source: `docs/artifact.html`).

The rules come from a read of the whole Odoo test suite (community and
enterprise, master, December 2026) and its fix history: about 38,200 Python
test methods, 23,400 HOOT tests and 1,800 tours. Nothing was timed; the time
figures are quoted from Odoo commit messages. See
`skills/odoo-test-guideline/references/evidence.md`.

Evaluation: five real cases, all checks passed with the skills (21/21) against
16/21 without. The short version scores the same as the first long one with
about 5% fewer tokens.

## What is inside

| Path | What it is |
| --- | --- |
| `skills/odoo-test-guideline/SKILL.md` | Test or skip, the level, facts that are easy to get wrong, lookups on a cheap model, answer format |
| `skills/odoo-test-guideline/references/evidence.md` | Each rule with its evidence and how it was obtained |
| `skills/odoo-test-guideline/evals/` | Four test cases (prompt, expected result, graders) |
| `skills/odoo-test-pruning/SKILL.md` | Audit, order of work, when two tests are really redundant, the removal proof, report table |
| `skills/odoo-test-pruning/scripts/find_test_home.py` | Read-only, standard library only. `--terms` ranks existing Python, HOOT and tour tests for a module and a few words; `--audit` lists identical test bodies, unconditional skips, tests with no assertion and untagged HOOT tests |
| `skills/odoo-test-pruning/references/removing-tests.md` | Cases that look redundant but are not, moving a tour down, example commits |
| `skills/odoo-test-pruning/references/services-scope.md` | Optional: checked candidates for the services apps (planning, field service, helpdesk, timesheets, project) |
| `skills/odoo-test-pruning/evals/` | One test case |
| `skills/odoo-test-check/SKILL.md` | The rules the checker enforces and how to run it |
| `skills/odoo-test-check/scripts/check_changed_tests.py` | Read-only, standard library only. Checks the changed test files of a repo (`--base origin/<branch>` for a whole branch, `--files` for given files) |

## Install

Claude Code, for you in every project:

```sh
git clone https://github.com/kush-odoo/odoo-test-guideline.git ~/src/odoo-test-guideline
mkdir -p ~/.claude/skills
ln -s ~/src/odoo-test-guideline/skills/odoo-test-guideline ~/.claude/skills/
ln -s ~/src/odoo-test-guideline/skills/odoo-test-pruning ~/.claude/skills/
ln -s ~/src/odoo-test-guideline/skills/odoo-test-check ~/.claude/skills/
```

Install the pair together: each one hands the other half of the job to its
partner. The checker is optional.

The finder looks for checkouts in `$ODOO_SRC` and `$ODOO_ENTERPRISE`, else
`~/Workspace/{odoo,enterprise}` or `~/src/{odoo,enterprise}`:

```sh
python3 skills/odoo-test-pruning/scripts/find_test_home.py sale_stock --terms delivery_status --ref origin/master
python3 skills/odoo-test-pruning/scripts/find_test_home.py --audit stock helpdesk
```

## Using it

The agent loads the skill on its own when you ask for a test ("add a
regression test", "where does this test go", "tour, HOOT or Python", "can we
drop these tests"). You can force them with `/odoo-test-guideline` or
`/odoo-test-pruning`. They only advise; they write or delete tests when you ask.
