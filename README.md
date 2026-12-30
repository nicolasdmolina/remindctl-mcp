# remindctl-mcp

A stdio MCP server for Apple Reminders through `remindctl`. Reminder data remains in Apple Reminders and synchronizes through iCloud. This fork keeps the upstream MIT license and attribution.

For everyday use from either Mac or any local harness, use [the shared authenticated client](clients/README.md) and [agent skill](SKILL.md). The Mini owns the deployed service; both workspaces hold source and client definitions. Credentials and live service state stay outside the workspace. [Fleet verification](clients/fleet-status.md) distinguishes configured clients from live tests.

## Tools

Exactly eight tools are exposed:

- `reminders_show`
- `reminders_search`
- `reminders_lists`, read-only list metadata or contents
- `reminders_add`
- `reminders_edit`, including moving a reminder by changing `reminder_list`
- `reminders_complete`
- `reminders_delete`
- `mail_unread`, read-only: sender, subject, time and account of unread inbox mail from the last days

`mail_unread` reads the local Comail app on the Mini through `../comail/comail_cli.py`. It returns no message text and cannot open, send, move or mark mail. Anyone who can sign in to the hosted service can read those senders and subjects. Accounts that need a new sign-in in Comail are left out and named in `signed_out`.

There is no raw command tool, remote permission-grant tool, list creation/deletion tool, shell executor or export tool. Names, identifiers and option values cannot inject CLI switches. Errors produce MCP tool errors rather than successful text responses. Each operation checks Reminders access in the current process context first and fails closed if unavailable. It never requests access automatically.

## Run

Requires macOS, `/opt/homebrew/bin/remindctl`, and uv.

```sh
uv sync --frozen
.venv/bin/python server.py
```

The SDK version is recorded in `uv.lock`. The server uses stdin/stdout for MCP. Use absolute paths in service configuration.

## Verify

```sh
.venv/bin/python -m unittest -v test_server test_responsiveness test_unread_mail
.venv/bin/python verify_stdio.py
```

Unit tests use synthetic subprocess responses and do not access Reminders. The real stdio probe initializes MCP, verifies the tool allowlist and attempts a read scoped to `Agent Test`. It never writes and suppresses reminder contents. Exit 2 means the real read is blocked; a successful tool discovery is not a successful Reminders integration or CRUD acceptance test.

## macOS access

Run `remindctl status --json` in the actual owning service context. Permission from Terminal does not prove a separate LaunchAgent can access Reminders. A human must approve the correct app/client through macOS; do not edit TCC databases or reset another app's grants. Preserve the authorized executable identity and repeat access checks after updates and service restarts.

`remindctl doctor --for-agent` in CLI 0.3.2 also inspects the private rich store and can hang; use a timeout. Its output is not equivalent to EventKit full-access status. Do not publish diagnostics containing unrelated reminders.

## Remote hosting

The stdio server itself has no remote authentication. Never expose it anonymously. An independently reviewed OAuth gateway can provide HTTPS MCP at `/mcp`; its discovery, registration, consent and callback paths need the same origin. Restrict GitHub sign-in to the owner, keep credentials and persistent token/signing state outside this repository, and verify real external access before claiming a connector works.

Deployment is not implied by this source. Review the selected proxy release's security reports and client compatibility before public exposure. A hidden or unauthenticated upstream endpoint must not bypass the gateway.

## Test safety

Live tests must touch only lists explicitly authorized by the user. Do not move a reminder into another existing list to satisfy a test. Between-list testing requires a separately authorized second test list. iCloud sync and iPhone notifications require independent device confirmation.
