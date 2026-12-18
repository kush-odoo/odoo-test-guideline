---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

An AI assistant told me these pairs are redundant and that I can delete the second test of each, on origin/master of community. Is that right? Report only, don't change the repo.
- addons/stock/tests/test_stock_flow.py: test_71_picking_state_all_at_once_force_assign and test_73_picking_state_partial_force_assign
- addons/mrp/tests/test_multicompany.py: test_bom_1 and test_bom_2
- addons/account/tests/test_account_payment_register.py: the two tests starting around lines 1053 and 1092
The odoo and enterprise repos are checked out locally.
