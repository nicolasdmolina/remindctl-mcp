---
name: remindctl-mcp
description: Apple Reminders, Nicky's to-do list. Use to add, read, edit, complete or delete reminders and phone notifications from either Mac or any local harness, for "remind me" requests, and for `[Agent]` follow-up items.
---

Apple Reminders is Nicky's to-do list, synced by iCloud. This file owns the reminder rules for every agent.

## Access

Use the `apple-reminders` MCP server and its seven dedicated `reminders_show`, `reminders_search`, `reminders_lists`, `reminders_add`, `reminders_edit`, `reminders_complete` and `reminders_delete` tools. The server also has `mail_unread`, a read-only list of unread mail (sender, subject, time, account) for the iPhone Inbox widget; use Comail for any other email work. A harness may prefix the tool names with its server namespace.

If the current harness does not expose MCP tools, use `~/.local/bin/reminders tools` for the current schemas, then `~/.local/bin/reminders call <tool> --arguments '<JSON object>'`. This command uses the same authenticated remote service and works from either Mac. Example read: `~/.local/bin/reminders call reminders_lists --arguments '{}'`. Start a fresh session after a new registration. See [client setup and verification](clients/README.md) for authentication, installation, or compatibility failures.

- There is no raw command or remote authorization tool. Do not invent one.
- `reminders_lists` is read-only. It does not create, rename or delete lists.
- The Mini service owns Reminders permission; the MacBook and local clients need only their own OAuth sign-in. If service access is unavailable, ask the owner to authorize the actual Mac service context. Do not trigger permission prompts remotely, edit TCC state or assume Terminal's grant carries into launchd.
- Keep GitHub app credentials, OAuth tokens, signing keys, and backups outside the workspace. Each Mac authenticates independently; never copy OAuth caches between devices. OAuth consent must target the intended client and owner account `nicolasdmolina`.

## Requests from Nicky

- Add a requested to-do right away, within the request's authority, and report its list and due date. Ask only when needed.
- For "remind me" or "set a reminder", ask whether Nicky wants an Apple Reminder or an agent-run alert. That choice does not authorize a new scheduler.
- Due time and alarm time are separate fields. Set them explicitly where the user requests a notification, then read back the created reminder.

## Lists

- Use the topic lists `School` (classes, homework, tests), `College` (applications, essays, scores, counselor meetings, resume), `IDG` (Intelligence Diffusion Group work and products) and `Personal` (everything else). Do not create ownership lists or use the default `Reminders` list. The MCP cannot create lists; ask Nicky if an appropriate list is missing.
- Set the intended list explicitly when adding a reminder. Moving a reminder uses `reminders_edit` with `reminder_list`.

## Ownership markers

- Ordinary unmarked reminders belong to Nicky and are not autonomous queue work. `[Nicky]` is an explicit human decision handoff, not a required label for ordinary human tasks.
- The exact title prefix `[Agent]` marks a for-agent item and is required on every agent self-followup while the agent remains responsible. `[Agent · Ready]` means agent-owned, actionable and available for pickup. These are title prefixes, not native tags: the MCP has no tag fields.
- Ready never grants new authority. Enqueue only authorized followups, with enough context, the next action, acceptance and verification criteria, dependencies and the existing authority in the notes. Other agents may enqueue authorized followups. Never bulk infer ownership or retag existing tasks.
- Rollout is explicit delegation only: no automatic pickup runner is enabled until Nicky designates a single one. Notes claims and rereads are not atomic locks, so do not run competing consumers or treat a claim note as mutual exclusion. See [rollout boundaries](clients/ownership-rollout.md).

## Changing a reminder

- Read the target reminder first and use its complete stable ID rather than a mutable index.
- At claim or block, strip ` · Ready` and keep `[Agent]` while agent-responsible. If blocked on Nicky, use `[Nicky]` with the specific decision question. Restore Ready only when the item is actionable, authorized and released for pickup.
- Preserve existing notes, due date, alarm, URL and list when changing ownership; append claim and status evidence rather than replacing notes, then reread. Make no routine phone alarms or schedule changes.
- New agent-owned items have no alarm unless Nicky explicitly asks for human notification. Omitting an alarm field is not proof of silence when a timed due date can create one: inspect current schemas and read back the actual fields, and if no supported no-alarm control can guarantee silence, block the write rather than improvise.
- Complete an item only after verifying the requested outcome and reading back the completion.
- Obtain the user's authorization before consequential writes or deletion; a narrow test request does not authorize changes outside the named test list.
- Deployment and compatibility tests use only the `Agent Test` list and exact newly owned IDs, and require explicit test authorization.
- Report failed or unverified operations honestly. Tool discovery is not live CRUD acceptance. iPhone notification delivery requires device confirmation.
