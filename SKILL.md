---
name: remindctl-mcp
description: Read or update Apple Reminders using the restricted remindctl MCP tools.
---

Use the seven dedicated `reminders_show`, `reminders_search`, `reminders_lists`, `reminders_add`, `reminders_edit`, `reminders_complete` and `reminders_delete` tools.

- There is no raw command or remote authorization tool. Do not invent one.
- `reminders_lists` is read-only. It does not create, rename or delete lists.
- Read the target reminder first and prefer its complete stable ID rather than a mutable index.
- Set the intended list explicitly when adding a reminder. Moving a reminder uses `reminders_edit` with `reminder_list`.
- Due time and alarm time are separate fields. Set them explicitly where the user requests a notification, then read back the created reminder.
- Obtain the user's authorization before consequential writes or deletion; a narrow test request does not authorize changes outside the named test lists.
- If access is unavailable, ask the owner to authorize the actual Mac service context. Do not trigger permission prompts remotely, edit TCC state or assume Terminal's grant carries into launchd.
- Report failed or unverified operations honestly. Tool discovery is not live CRUD acceptance. iPhone notification delivery requires device confirmation.
