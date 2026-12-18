---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I'm fixing a crash in mail: an incoming email with an attachment of content type 'drawing/x-dwf' raises KeyError in message_parse. The fix adds 'drawing/x-dwf' to BAD_CONTENT_TYPES in addons/mail/models/mail_thread.py. Work from community commit ac4a9aff656f^ (git show / git grep on that ref, ignore anything later). What should I do for the test? Don't write files in the repo, just tell me. The odoo and enterprise repos are checked out locally.
