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

## Planning, field service, rental and POS bridges

| Behaviour area | Best home (level) | Why |
|---|---|---|
| Allocated hours, percentage, template datetime compute, open shifts (regular calendar) | `planning/tests/test_planning.py::TestPlanning` (Python, TransactionCase-style) | 97 tests already, owns `slot`, `template`, flexible/duration calendars in setUpClass (:19-:98) |
| Allocated hours with contract/version changes, flexible contracts | `planning/tests/test_planning_slot.py::TestPlanningContract` | owns two contract versions and shared flexible calendars (:13-:50) |
| Recurrence generation, repeat settings, DST | `planning/tests/test_recurrency.py::TestRecurrencySlotGeneration` (contract variants: `TestPlanningContract` :1260 in the same file) | 34 recurrence tests, `random_monday_date` fixture, setUpClass :19 |
| Auto-plan, base module (hours/roles/flexible) | `TestPlanning` in `test_planning.py:763-:1743` | 9 auto-plan tests live there |
| Auto-plan of customer interventions (gaps, travel time, rollback, priority) | `planning_field_service/tests/test_planning_field_service_auto_plan.py::TestPlanningFieldServiceAutoPlanAssignment` | helpers `_create_resource`, `_create_open_shift`, `_run_auto_plan` (:220-:300) |
| Travel-time reschedule | same file, `TestPlanningFieldServiceRescheduleWithTravelTimes` :873 | |
| Auto-plan of sale order lines (plan order) | `sale_planning/tests/test_sale_planning.py::TestSalePlanning` :59-:228 | |
| Publish/send/reassign emails, non-HR manager flows | `planning/tests/test_publication.py::TestPlanningPublishing` | 16 tests, 11 are "without_hr_rights", MailCase |
| WhatsApp medium | `whatsapp_planning/tests/test_whatsapp_planning.py::TestWhatsappPlanning` | only class |
| Shift switching / self-assign (backend rule) | `test_planning.py::TestPlanning.test_shift_switching` :414 / `test_shift_switching_multiple_employees` :471 | Python already asserts requests, reassign, mails |
| Shift switching UI wording/alert | `planning/static/tests/planning_form.test.js` (HOOT; the file is untagged today, so tag the new test `desktop`) for form reactivity; `test_planning.py::TestPlanning.test_shift_switching_multiple_employees` for `request_to_switch_msg` compute; not a tour | alert renders Python-computed `request_to_switch_msg` in XML `<div role="alert">` |
| Copy previous period / duplication | `planning/tests/test_period_duplication.py::TestPeriodDuplication` (16 tests) | |
| Access rights / record rules | `planning/tests/test_user_access.py::TestUserAccess` (note: one HttpCase class, 27 tests) | owns 7 users + recurring slots |
| Gantt progress bar | `test_planning.py::TestPlanning` (5 tests :1232, :1250, :1766, :2478, :2598), HR variants `test_hr.py::TestPlanningHr.test_gantt_progress_bars` :288; no single home today | |
| Planning report PDF | `test_planning_report.py::TestPlanningReport` | |
| Dashboard numbers | Python `test_planning_dashboard.py::TestPlanningDashboard`; card rendering in `planning_dashboard.test.js` | |
| Gantt JS behaviour (split tool, drag, buffers) | `planning/static/tests/planning_gantt.test.js` (desktop, 34 tests) | |
| Calendar/kanban/tree view JS | `planning_calendar.test.js`, `planning_kanban.test.js`, `planning_tree.test.js` | |
| Field-service sign-in, break time, chatter subscription, gantt data | `planning_field_service/tests/test_planning_field_service_flow.py::TestPlanningFieldServiceFlow` | |
| Confirmation email on publish | `test_planning_field_service_confirmation_email.py` | |
| Geolocation (Python) / (JS) | `test_planning_field_service_flow_with_geolocation.py` / `planning_field_service_geolocation.test.js` | |
| Completion generating timesheets/SOL, invoicing, Anglo-Saxon status | `planning_field_service_sale_timesheet/tests/test_industry_fsm_sale_flow.py::TestFsmFlowSale` | setUpClass puts intervention in progress (:19-:29) |
| Warranty pricing | `planning_field_service_sale_timesheet/tests/test_planning_slot.py::TestPlanningSlot` :44, :73 | |
| Travel fee/quantity | `test_planning_field_service_with_travel_invoice.py` | |
| Stock moves, lots, serials, routing, kits | `planning_field_service_sale_stock/tests/test_fsm_stock.py::TestPlanningFieldServiceStock` | fixture in setUpClass :30 |
| Equipment (customer-owned lots on the slot) | `planning_field_service_stock/tests/test_planning_equipment.py` (visibility/ACL) ; `planning_field_service_sale_stock/tests/test_fsm_equipment.py` (built from material) | |
| Maintenance contracts | `planning_field_service_stock_subscription/tests/test_shift_equipment.py` / `test_contract_equipment.py` / `test_lot_subscriptions.py` | share `MaintenanceContractCommon` |
| Worksheet, report send/sign | `planning_field_service_worksheet/tests/test_planning_slot.py` / `test_worksheet.py`; with sale: `planning_field_service_sale_worksheet/tests/test_worksheet.py` | |
| Portal intervention page / chatter | `planning_field_service/tests/test_portal.py` (HttpCase) | |
| Rating email | `planning_field_service/tests/test_planning_field_service_rating.py` (base); bridge-specific gating in `.../sale_timesheet/tests/test_rating.py` and `.../worksheet/tests/test_rating.py` | |
| Barcode scan | `planning_field_service_sale_timesheet_barcodes/tests/test_barcode_scan.py` | |
| Helpdesk ticket to intervention | `helpdesk_planning_field_service/tests/test_helpdesk_planning_field_service.py` | |
| SO project/SOL link on shifts | `sale_project_forecast/tests/test_sale_planning.py` | |
| Forecast/analysis report measures | `project_timesheet_forecast_sale/tests/test_forecast_report_analysis.py` | |
| Rental shift/resource conflicts | `sale_renting_planning/tests/test_rental_planning.py` | |
| POS payment by resource | Python `pos_sale_planning/tests/test_pos_order.py`; JS `static/tests/unit/models/pos_order.test.js` | |
| Subscription shifts | `planning_sale_subscription/tests/test_subscription_shift.py` | |

## Helpdesk, timesheets, project enterprise

| Behaviour area | Extend this | Level | Notes |
|---|---|---|---|
| SLA criteria/deadline/status/success rate | `helpdesk/tests/test_helpdesk_sla.py:15 HelpdeskSLA` (helper `create_ticket` :~120, `_ticket_patch_now`) | Python | Already has teams/stages/tags/SLAs in setUpClass |
| SLA by product/customer (sale link) | `helpdesk_sale_timesheet/tests/test_product_sla.py:9 TestHelpdeskSaleTimesheetSLA` | Python | not `test_helpdesk_sla.py` there |
| Ticket assignment (random/balanced/tags) | `helpdesk/tests/test_helpdesk_flow.py:16 TestHelpdeskFlow` (`test_team_assignation_*` :181-:420) | Python | with time off: `helpdesk_holidays/tests/test_helpdesk_holidays.py:16` |
| Ticket access/visibility | `test_helpdesk_flow.py:25-:122` (rights), `test_helpdesk_team_privacy_visibility.py:12` (team privacy) | Python | |
| Email gateway/alias/templates | `helpdesk/tests/test_helpdesk_mail_features.py:10` | Python (post_install, MailCommon) | |
| Portal closing/rating link | `helpdesk/tests/test_helpdesk_portal.py:10`, `test_helpdesk_rating.py:16` | Python `url_open` | keep as HttpCase only if you need url_open |
| Portal ticket form (public website) | `website_helpdesk/tests/test_helpdesk_portal.py:12 HelpDeskPortal` | Python `url_open`; tour only for modal flows | |
| Livechat /ticket command, chatbot step | `website_helpdesk_livechat/tests/test_website_helpdesk_livechat.py:14`, `test_chatbot_create_ticket.py:9` | Python; HOOT for the discuss panel/dialog | tour only for the visitor-side widget |
| After-sales: refund/credit note | `helpdesk_stock_account/tests/test_helpdesk_stock_account.py:9`, `helpdesk_account/tests/test_helpdesk_account.py:9` | Python | |
| After-sales: return/picking | `helpdesk_stock/tests/test_helpdesk_stock.py:11` | Python | |
| After-sales: repair | `helpdesk_repair/tests/test_helpdesk_repair.py:9` | Python | |
| After-sales: coupon | `helpdesk_sale_loyalty/tests/test_helpdesk_sale_loyalty.py:9` (1 test) | Python | |
| Task <-> ticket conversion | `project_helpdesk/tests/test_tasks_tickets_conversion.py:10` (base wizard), `helpdesk_timesheet` conversion tests for timesheet re-linking, `helpdesk_sale_timesheet/.../test_tasks_tickets_conversion_sol.py:11` for SOL | Python | |
| Ticket/lead conversion | `crm_helpdesk/tests/test_crm_helpdesk_convert_lead.py:11`, `..._convert_ticket.py:12` | Python | |
| Timesheet on ticket (link, partner, project) | `helpdesk_timesheet/tests/test_timesheet.py:14` | Python | |
| SOL/billing on ticket | `helpdesk_sale_timesheet/tests/test_sale_timesheet_in_ticket.py:11` | Python | |
| Timesheet validation / approver / backup | `timesheet_grid/tests/test_access_rights.py:13` (rights, last-validated date), `test_timesheet.py:17` (grid validate), `test_timesheet_approval_backups.py:11` | Python | |
| Timesheet billing / invoicing validated | `sale_timesheet_enterprise/tests/test_sale_validated_timesheet.py:13` | Python | |
| Timesheet KPI/leaderboard server data | `sale_timesheet_enterprise/tests/test_ranking.py:10`, `test_timesheet.py:8` | Python | |
| KPI/leaderboard UI | `sale_timesheet_enterprise/static/tests/timesheet_grid_my_timesheets_kpi_leaderboard.test.js` | HOOT | |
| Timer / systray server logic | `timesheet_grid/tests/test_record_time.py:16` (move ORM tests to `test_analytic_line.py:12`) | Python | |
| Timer / systray UI | `timesheet_grid/static/tests/timesheet_systray.test.js` | HOOT, tag `desktop` | helpdesk/sale variants in their own module |
| Grid view (timesheet-specific rendering) | `timesheet_grid/static/tests/timesheet_grid.test.js` | HOOT, tag `desktop` | generic grid behaviour belongs in `web_grid/static/tests/grid_view.test.js` |
| Overtime compute | `timesheet_grid/tests/test_overtime.py:7`, `test_analytic_line.py:12` | Python | tour only to show the bar (already 2 tours) |
| Timesheet Assistant rules (regex) | `timesheet_grid/tests/test_assistant.py:13` (shipped rules, subTest) | Python | |
| Timesheet Assistant aggregation/UI | `timesheet_grid/static/tests/timesheet_assistant.test.js` | HOOT; parametrise rule cases | |
| Overtime / unavailability | `timesheet_grid/tests/test_analytic_line.py:12` (`grid_unavailability`) | Python | |
| Gantt rescheduling/dependencies | `project_enterprise/tests/test_gantt_reschedule_dates.py:14` (base: ProjectEnterpriseGanttRescheduleCommon) | Python | dependency warning compute: same class |
| Smart scheduling / allocated hours | `project_enterprise/tests/test_smart_schedule.py:14`; capacity split `test_task_gantt_view.py:13` | Python | |
| Planning overlap | `project_enterprise/tests/test_planning_overlap.py:14` | Python | |
| Gantt group-expand/deadlines | `project_enterprise/tests/test_task_gantt_view.py:13` | Python | |
| Gantt UI (pills, popover, connectors) | `project_enterprise/static/tests/task_gantt.test.js` / `task_gantt_dependency.test.js`; generic = `web_gantt` | HOOT | only when project-specific |
| Project time off | `project_holidays/tests/test_project_leaves.py:14` | Python | |
| Budget | `project_account_budget/tests/test_project.py:14` | Python | |
| Project access rights/sharing | community `C:project/tests/test_access_rights.py`, `test_project_sharing.py:92`; enterprise only `project_enterprise/tests/test_portal.py:8`, `sale_timesheet_enterprise/tests/test_project_sharing.py:14` | Python | |
| Subscription tasks | `project_sale_subscription/tests/test_subscription_task.py:13` | Python | |
| Renting -> project | `sale_renting_project/tests/test_rental_project.py:10` | Python | |
