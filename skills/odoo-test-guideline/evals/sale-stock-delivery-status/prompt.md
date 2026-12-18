---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

sale order with a storable product and a service line: the delivery status is wrong because _compute_delivery_status in addons/sale_stock/models/sale_order.py also looks at qty_delivered of the service line. i filter the lines on qty_delivered_method == 'stock_move' now. need a regression test, where do i put it and what kind? base is community commit 2ec02a756344^, please don't look at later commits. no edits in the repo, answer only. The odoo and enterprise repos are checked out locally.
