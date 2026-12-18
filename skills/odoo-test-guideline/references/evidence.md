# Evidence behind the rules

From a read of the community and enterprise test suites and history on `origin/master`, 16
December 2026. Nothing was run or timed for it: speed figures are quoted from commit messages.
"Counted" = script over the whole suite or history. "Read" = a sample judged by one reader.

| Rule | Evidence | Kind |
| --- | --- | --- |
| Suite shape | about 38,200 Python tests, 23,400 product HOOT tests, 1,800 tours | counted |
| Extend an existing file | 838 of 877 Python fixes with one test file edited an existing one (95.6%); 622 of them added exactly one method, 126 added none | counted |
| Test in the module that owns the code | 733 of 847 fixes (86.5%); the rest mostly downstream modules and `test_mail` | counted |
| The search steps find the file | 21 of 29 trials, but the answer was known in 24; 4 of 5 blind. Expect misses on access and mixins | read |
| Skipping is sometimes right | of 100 random fixes 50 had no test: 29 reasonable, 21 questionable | read |
| A small diff is no reason to skip | five of those 21 were one to four lines | read |
| Same behaviour breaks again | payroll field groups fixed five times (`l10n_ch_hr_payroll`), sale commission report ids three times, before a test | read |
| A tour is the last choice | 70 tours: 59% need browser and server, 17% could be HOOT, 17% Python, 7% smoke or onboarding; about ±11 points | read |
| Tours break for other reasons than bugs | 600 fixes in 24 months touched only tours or tests; by subject, about 38% selectors, 28% timing | counted by keyword |
| Tag HOOT tests | 12,805 tests (55%) have no tag and run in both suites | counted |
| `for` loop in HOOT | 86 parametrised tests use one; there is no `test.each`, and duplicate names throw | counted, read in source |
| Setup is the lever | odoo `c96ace390877`: 1,126 tests, 30m35s to 25m24s (-17%), company creations 152 to 27; local databases, without install and assets | commit message |
| Exact duplicates are rare | 69 groups of identical bodies in Python, of which roughly 41 are legitimate | counted, split not verified |
| Removals with a named covering test hold | no revert cites any of 15 removal or speed-up commits checked; several are only days old | counted |

Official rule on fixes: `skills/odoo-git/SKILL.md` in the odoo repository (master): "A bug fix
comes with a test that reproduces it when one is possible", seen failing without the fix, and
an existing test counts only if it fails once the fix is undone.

Summary page: `docs/artifact.html` in this repository.
