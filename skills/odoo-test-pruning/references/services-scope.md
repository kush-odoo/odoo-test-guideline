# Services scope: where behaviour is tested today

Planning, field service, helpdesk, timesheets and project enterprise, read on enterprise
`origin/master`, December 2026. Line numbers drift: search the name. If a file is gone, use
`scripts/find_test_home.py` and fix the row here.

## Checked cleanup candidates

| Where | What | Do |
| --- | --- | --- |
| `helpdesk/tests/test_helpdesk_sla.py` `test_sla_tag`, `test_sla_single_tag` | same body | keep one |
| `timesheet_grid` `test_aw_rule_check_regex` in `test_aw_rule.py` and `test_assistant.py` | same test in two files | keep one |
| `planning/tests/test_user_access.py` `test_internal_user_can_see_own_progress_bar`, `..._others_...` | same body, no assertion | fix: neither tests what it says |
| `helpdesk_timesheet/tests/test_helpdesk_ticket.py:60` | name and body disagree | fix |
| `planning/tests/test_recurrency.py:943` | weak assertion | fix |
| `planning_field_service_sale_timesheet` `test_invoicing_flow` | skipped for good | revive or drop |
| helpdesk "Configure Team" menu in list and kanban | code checks both view types | not redundant; one test may loop over both |
| timesheet KPI header in list, kanban and grid | each view has its own renderer and model | keep one small test per view, details in one |
| planning auto-plan `test_planning_field_service_auto_plan.py:471` and `:504` | look alike | not a pair, keep both |

## Where to place or extend services tests

Find the closest existing test with `scripts/find_test_home.py <modules> --terms <words>`
on the current checkout.
