---
name: odoo-test-pruning
description: >-
  Cuts Odoo test time without losing protection: finds duplicate, redundant,
  over-heavy or misplaced tests (tours that could be Python or HOOT, untagged
  HOOT tests running twice, HttpCase classes that never use a browser) and
  proves each removal with the test that still covers it. Use when asked to
  speed up a module's tests or a runbot build, or whether tests can be merged,
  dropped, moved to a lower level or retagged.
---

# Odoo test pruning

Removing a test is safe only when another test still fails for the same bug.

1. Leads: `python3 -I <skill>/scripts/find_test_home.py <module> [...] --audit
   --ref origin/<branch>` lists identical bodies, unconditional skips, tests with no
   assertion and untagged HOOT tests. They are leads, not verdicts.
2. Most time is in setup, browser starts and repeated runs, not in duplicates: look
   there first (order of work in `references/removing-tests.md` §1).
3. Two tests are redundant only if they set up and act the same way, one asserts a
   subset of the other, and no code branch is reached by only one of them. Check each
   test really reaches what its name says; a misnamed one is fixed, not deleted.
4. Every removal names its covering test (`<file>::<test>`) and what it asserts. Move
   missing assertions there first, then break the protected line and see that test
   fail.
5. Report a table: test, action (drop, merge into, move to Python or HOOT, tag, fix),
   still covered by, risk, time saved. Write "not measured" unless a run gave the
   number.

When subagents are available and the module set is large, hand the location work
(running the audit, listing tests and their `file:line`) to the fastest, lowest-effort
model (in Claude Code the read-only `Explore` agent, or a `haiku` subagent). Ask for
locations only, and read the bodies you judge yourself: whether two tests are
redundant, and the removal proof, stay with the current model. For one module or a
few named tests, search yourself.

Read `references/removing-tests.md` before proposing removals: it has the pairs that
look redundant but are not, how to move a tour down, and example commits. Services
apps (planning, field service, helpdesk, timesheets, project):
`references/services-scope.md`. Whether a new test is needed at all:
`odoo-test-guideline`.
