# Odoo test guideline

Two small agent skills for tests in any Odoo module. Neither needs another skill.

- `odoo-test-guideline`, before a test is written: does this fix need a test or
  is it one of the stated exceptions, and at which level: Python
  (`TransactionCase`, `Form`, `HttpCase`), HOOT or a tour. Two rules, about 440
  words.
- `odoo-test-check`: scripts, so the rules cost almost no context.
  - `check_changed_tests.py` reads the changed test files and flags untagged HOOT
    tests (they run twice, desktop and mobile), Python tests with no assertion,
    unconditional skips, `HttpCase` classes that never open a page or route, new
    tours, and `at_install` where `post_install` is the default (saas-19.1+).
  - `find_test_home.py` finds the existing test closest to a behaviour
    (`--terms`), or lists cleanup leads in a module (`--audit`: identical bodies,
    skips, tests with no assertion).

They sit next to Odoo's own skills (`odoo/skills` on master), whose
`odoo-guidelines` and `odoo-web-guidelines` say how to write a test well: base
classes, default tags, silent skips, query counts, cursor time, HOOT absence
checks and timers. These cover what those leave open: whether to test, at which
level, desktop and mobile tags, and which tests can go. Install both; where they
meet (the default tag, `BaseCommon`) these defer to the official ones.

Summary page with the numbers behind the rules:
<https://kush-odoo.github.io/odoo-test-guideline/artifact.html>
(source: `docs/artifact.html`).

The rules come from a read of the whole Odoo test suite (community and
enterprise, master, December 2026) and its fix history: about 38,200 Python
test methods, 23,400 HOOT tests and 1,800 tours. Nothing was timed; the time
figures are quoted from Odoo commit messages. See
`skills/odoo-test-guideline/references/evidence.md`.

Evaluation: on the case that separates them (a tour asked for a flow an existing
HOOT test covers), the two-skill version scores 4/4 like the earlier three-skill
version, at 54k tokens against 59k; without a skill, 0/4. On the redundant-pairs
case all three score 5/5, so that one no longer needs a skill.

## What is inside

| Path | What it is |
| --- | --- |
| `skills/odoo-test-guideline/SKILL.md` | Every fix comes with a test that fails without it (and the exceptions); test at the lowest level that can fail |
| `skills/odoo-test-guideline/references/evidence.md` | Each rule with its evidence and how it was obtained |
| `skills/odoo-test-guideline/evals/` | Four test cases (prompt, expected result, graders) |
| `skills/odoo-test-check/SKILL.md` | How to run the two scripts, what each finding means, when two tests are really redundant |
| `skills/odoo-test-check/scripts/check_changed_tests.py` | Read-only, standard library only. Checks the changed test files of a repo (`--base origin/<branch>` for a whole branch, `--files` for given files) |
| `skills/odoo-test-check/scripts/find_test_home.py` | Read-only, standard library only. `--terms` ranks existing Python, HOOT and tour tests for a module and a few words; `--audit` lists cleanup leads |
| `skills/odoo-test-check/evals/` | One test case |

## Install

Claude Code, for you in every project:

```sh
git clone https://github.com/kush-odoo/odoo-test-guideline.git ~/src/odoo-test-guideline
mkdir -p ~/.claude/skills
ln -s ~/src/odoo-test-guideline/skills/odoo-test-guideline ~/.claude/skills/
ln -s ~/src/odoo-test-guideline/skills/odoo-test-check ~/.claude/skills/
```

For one fix in one module, the checker alone is often enough.

The finder looks for checkouts in `$ODOO_SRC` and `$ODOO_ENTERPRISE`, else
`~/Workspace/{odoo,enterprise}` or `~/src/{odoo,enterprise}`:

```sh
python3 skills/odoo-test-check/scripts/find_test_home.py sale_stock --terms delivery_status --ref origin/master
python3 skills/odoo-test-check/scripts/find_test_home.py --audit stock helpdesk
```

## Using it

The agent loads the skill on its own when you ask for a test ("add a
regression test", "tour, HOOT or Python", "can we drop these tests"). You can
force them with `/odoo-test-guideline` or `/odoo-test-check`. They only advise;
they write or delete tests when you ask.
