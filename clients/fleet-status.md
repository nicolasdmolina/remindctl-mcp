# Fleet verification

Verified October 28, 2026, America/New_York. The same source and dependency locks are installed at `~/workspace/tools/remindctl-mcp` on the Mac Mini and MacBook. This was a one-time source synchronization, not a new recurring synchronization service.

Both Macs independently authenticated to the existing Mini service using public-client OAuth with PKCE. Each has its own private token cache and refresh token; no OAuth or GitHub credentials were copied. Access tokens have approximately one-day lifetimes. Refresh tokens are present; expiry-driven refresh has not been forced as a separate test.

## Tested boundaries

| Client or check | Mac Mini | MacBook |
| --- | --- | --- |
| Shared MCP launcher and command adapter | Authenticated read and full CRUD passed | Authenticated read and full CRUD passed |
| Claude Code | Native connection passed | Native connection passed |
| Codex | Native connection, seven tools, enabled shared skill passed | Native connection, seven tools, enabled shared skill passed |
| Grok | Native connection passed | Native connection passed |
| Hermes default | Native connection, seven tools, shared-skill discovery passed | Native connection, seven tools, shared-skill discovery passed |
| Pi | Native connection passed | Native connection passed |
| Cursor | Registration verified; fresh GUI tool loading not exercised | Registration verified; fresh GUI tool loading not exercised |
| Antigravity CLI/IDE | Native CLI registration passed; GUI tool loading not exercised | Native CLI registration passed; GUI tool loading not exercised |
| Gemini | CLI not installed; not installed by this task | Native connection passed |
| OpenCode | CLI not installed; not installed by this task | Native connection passed; JSONC comments preserved |
| OpenHands | CLI not available; common command adapter remains usable | Native registration passed; new session needed to load it |
| Devin | No existing MCP config or available CLI was changed | Existing MCP config registered; desktop loading not exercised |
| Claude Chat / Desktop | Existing account-level OAuth connector retained | Same account-level connector; no duplicate local entry |

The prior deployment independently passed real Claude OAuth and MCP CRUD through Claude web, a Desktop read response, actual-service Reminders permission, supervised restart, and Nicky's confirmation of the actual iPhone notification. Those results are in the Mini's private deployment receipt. This fleet pass did not change the server, public routing, private 9443 handlers, FileVault, login settings, or running agent sessions.

## Live tests and cleanup

Each Mac created exactly one uniquely titled reminder in the existing Agent Test list. Both exercised list, add, show, edit, search, complete, and delete, then verified their exact full ID was absent. No other reminder or list was changed, and no list was created. No alarm was scheduled in this fleet pass. Both test items were deleted.

Five installer regression checks passed: preservation of JSONC comments and unrelated values, TOML idempotence, conflicting-entry refusal, symlink refusal, and preservation of other YAML sections. Native configuration readback and repeat-install previews verify idempotence. Dependency audit reported zero known vulnerabilities for the pinned installed Node dependency tree.

Shared skill links resolve to the workspace source in `.agents/skills`, `.claude/skills`, and `.codex/skills`. Both workspaces' AGENTS.md, tool index, and tool-discovery route point to that skill. The existing Hermes Apple Reminders skill retains its local-administration reference and points everyday fleet use to the shared client.

## Evidence and limits

Machine-local sanitized evidence lives under `~/.local/state/reminders-mcp-client/`: registration preimages and backups, `native-checks.json`, `codex-check.json`, and `crud-check.json`. These files distinguish registration from real connection and writes. Source parity is checked against exact file hashes after copying; machine-specific launcher paths are intentionally different.

Start a fresh harness session or refresh its MCP tools after installation. A file registration does not prove an already-open GUI has loaded it. Use `~/.local/bin/reminders` immediately if a session still has an old catalog. Existing tool-approval policies remain unchanged.

The Mini must be logged into its graphical session and online. Remote cloud runtimes require their own authorized connector and are outside this local two-Mac installation. Existing unrelated Hermes platform/plugin warnings were observed during skill discovery; Reminders MCP and skill checks still passed, and those unrelated configurations were left alone.

The progress dashboard is maintained under `clients/.dashboard/`. Its native preview was unavailable under this session's earlier local-file browser security rejection; no workaround was used to bypass that control.
