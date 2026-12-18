# Odoo test guideline

An agent skill that decides what to do about a test in any Odoo module before
it is written:

- does this fix need a test, or is it one of the few stated exceptions;
- which existing test to extend (file, class, method), or where a new one goes;
- which level: Python (`TransactionCase`, `Form`, `HttpCase`), HOOT or a tour,
  and desktop or mobile tags;
- which tests can be merged, moved from a tour to Python or HOOT, or removed,
  each removal naming the test that still covers it.

Summary page with the numbers behind the rules:
<https://kush-odoo.github.io/odoo-test-guideline/artifact.html>
(source: `docs/artifact.html`).

The rules come from a read of the whole Odoo test suite (community and
enterprise, master, December 2026) and its fix history: about 38,200 Python
test methods, 23,400 HOOT tests and 1,800 tours. Nothing was timed; the time
figures are quoted from Odoo commit messages. See
`skills/odoo-test-guideline/references/evidence.md`.

## What is inside

| Path | What it is |
| --- | --- |
| `skills/odoo-test-guideline/SKILL.md` | The decision order: name the bug, test or skip, find the existing test, extend or add, pick the level, keep it light, remove only with a named survivor, answer format |
| `scripts/find_test_home.py` | Read-only, standard library only. `--terms` ranks existing Python, HOOT and tour tests for a module and a few words; `--audit` lists identical test bodies, unconditional skips, tests with no assertion and untagged HOOT tests |
| `references/removing-tests.md` | How to prune: order of work, the proof, cases that look redundant but are not, moving a tour down, example commits |
| `references/evidence.md` | Each rule with its evidence and how it was obtained |
| `references/services-scope.md` | Optional: checked candidates for the services apps (planning, field service, helpdesk, timesheets, project) |
| `evals/` | Five test cases (prompt, expected result, graders) |

## Install

Claude Code, for you in every project:

```sh
git clone https://github.com/kush-odoo/odoo-test-guideline.git ~/src/odoo-test-guideline
mkdir -p ~/.claude/skills
ln -s ~/src/odoo-test-guideline/skills/odoo-test-guideline ~/.claude/skills/
```

It points to Odoo's official skills in the `odoo` repo (`odoo/skills/`:
`odoo-guidelines`, `odoo-web-guidelines`) for how a test is written, and to
`odoo-senior-dev` from [kush-odoo/odoo-skills](https://github.com/kush-odoo/odoo-skills)
for test-first and the revert check. It works without them, but install them
too for the full picture.

The finder looks for checkouts in `$ODOO_SRC` and `$ODOO_ENTERPRISE`, else
`~/Workspace/{odoo,enterprise}` or `~/src/{odoo,enterprise}`:

```sh
python3 skills/odoo-test-guideline/scripts/find_test_home.py sale_stock --terms delivery_status --ref origin/master
python3 skills/odoo-test-guideline/scripts/find_test_home.py --audit stock helpdesk
```

## Using it

The agent loads the skill on its own when you ask for a test ("add a
regression test", "where does this test go", "tour, HOOT or Python", "can we
drop these tests"). You can force it with `/odoo-test-guideline`. It only
advises; it writes or deletes tests when you ask.
