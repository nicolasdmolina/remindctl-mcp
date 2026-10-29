---
name: remindctl-mcp
description: Read, create, edit, complete, or delete Apple Reminders and phone notifications through the shared Mac Mini bridge, from either Mac or any local harness.
---

Use the `apple-reminders` MCP server and its seven dedicated `reminders_show`, `reminders_search`, `reminders_lists`, `reminders_add`, `reminders_edit`, `reminders_complete` and `reminders_delete` tools. A harness may prefix the tool names with its server namespace.

If the current harness does not expose MCP tools, use `~/.local/bin/reminders tools` for the current schemas, then `~/.local/bin/reminders call <tool> --arguments '<JSON object>'`. This command uses the same authenticated remote service and works from either Mac. Example read: `~/.local/bin/reminders call reminders_lists --arguments '{"names":"Agent Test"}'`. Start a fresh session after a new registration. See [client setup and verification](clients/README.md) for authentication, installation, or compatibility failures.

- There is no raw command or remote authorization tool. Do not invent one.
- `reminders_lists` is read-only. It does not create, rename or delete lists.
- Read the target reminder first and prefer its complete stable ID rather than a mutable index.
- Set the intended list explicitly when adding a reminder. Moving a reminder uses `reminders_edit` with `reminder_list`.
- Follow the workspace's list-routing guidance for normal tasks. Deployment and compatibility tests use only the existing Agent Test list and exact newly owned IDs.
- Due time and alarm time are separate fields. Set them explicitly where the user requests a notification, then read back the created reminder.
- Obtain the user's authorization before consequential writes or deletion; a narrow test request does not authorize changes outside the named test lists.
- The Mini service owns Reminders permission; the MacBook and local clients need only their own OAuth sign-in. If service access is unavailable, ask the owner to authorize the actual Mac service context. Do not trigger permission prompts remotely, edit TCC state or assume Terminal's grant carries into launchd.
- Keep GitHub app credentials, OAuth tokens, signing keys, and backups outside the workspace. Each Mac authenticates independently; never copy OAuth caches between devices. OAuth consent must target the intended client and owner account `nicolasdmolina`.
- Report failed or unverified operations honestly. Tool discovery is not live CRUD acceptance. iPhone notification delivery requires device confirmation.
