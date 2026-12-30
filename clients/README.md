# Reminders from every harness

The Mac Mini runs the Reminders service. Both Macs have this workspace source and a common authenticated client. Local harnesses connect through the `apple-reminders` MCP registration, or use `~/.local/bin/reminders` when they only support command-line tools. Both paths expose the same eight restricted tools and use the Mini's established service permission.

Endpoint: `https://nicolass-mac-mini.tail6333e8.ts.net/mcp`.

Claude Chat and Claude Desktop retain the existing account-level Apple Reminders OAuth connector. A duplicate local Desktop connector is deliberately not added. The shared stdio client serves Claude Code, Codex, Grok, Hermes default, Cursor, Antigravity, Pi, and the MacBook's Gemini/OpenCode/OpenHands installations. Existing Devin configuration is also registered where present. Cloud agents need their own authorized remote connection; local registrations do not configure cloud environments.

## Use

Ask the agent to use Apple Reminders. New sessions load newly installed registrations and skills. Current sessions may keep their old tool catalog; the CLI works immediately:

```sh
~/.local/bin/reminders tools
~/.local/bin/reminders call reminders_lists --arguments '{"names":"Agent Test"}'
```

Use [the shared skill](../SKILL.md) for list scope, exact IDs, writes, and explicit due/alarm handling. The service's timezone is America/New_York. Read back timed reminders before claiming a phone notification is scheduled; actual delivery still requires device confirmation.

## Installation and authentication

The workspace path is `~/workspace/tools/remindctl-mcp` on both Macs. Dependency versions are locked in `uv.lock` and `clients/package-lock.json`. The client pins `mcp-remote` 0.15.2. It uses OAuth with a public client, PKCE, and a loopback callback; it never needs the GitHub app secret.

From the repository root:

```sh
uv sync --frozen
npm ci --prefix clients --ignore-scripts --no-fund
python3.11 clients/configure.py          # preview only
python3.11 clients/configure.py --apply  # guarded additive registration
python3 clients/login.py                # human OAuth consent if needed
~/.local/bin/reminders verify           # read-only Agent Test probe
```

The installer uses the installed Hermes Python only to parse its YAML config. It preserves JSONC comments, unrelated settings, approval policies, and other MCP registrations. Conflicting entries or concurrent edits stop the affected write. Original config bytes are backed up privately before each change. It installs no agent applications and restarts no harnesses.

The `reminders` wrapper runs its project Python with `-E` so inherited `PYTHONPATH` or `PYTHONHOME` cannot replace the locked SDK with an agent runtime's packages. When installed and imported SDK versions disagree, check `mcp.__file__` before reinstalling dependencies. Run project CLI tests with `.venv/bin/python -E`; the real-SDK result tests catch incompatible response attributes that test doubles can hide.

Each machine has independent mode-700 state under `~/.local/state/reminders-mcp-client/`; OAuth files are mode 600. State, backups, and tokens never synchronize. The launcher uses a clean environment, fixed HTTPS endpoint, and silent transport; raw OAuth/transport diagnostics are discarded. `login.py` holds a temporary authorization URL in memory and provides a loopback-only handoff when the default browser is inaccessible. It prints only the local handoff address and a sanitized result. Close or let the bounded helper finish after signing in.

GitHub access remains restricted to `nicolasdmolina`. The Mini's service credentials, data, LaunchAgent and deployment receipt remain at their established private locations. Workspace source does not contain them. The service requires the Mini's graphical login and network access; MacBook sleep does not stop it.

## Verification and recovery

Start with `~/.local/bin/reminders doctor` when a connection fails. This is an
**offline** installation check: it reads no OAuth cache, contacts no service,
changes no permissions, and never reads or writes reminders. `LOCAL_CHECKS_PASS`
is not a live connection test. It reports missing dependencies and state-directory
problems without changing them.

The command adapter reports the failed phase (`client_startup`, `initialize`,
`tool_discovery`, or `tool_request`) without printing raw transport errors or OAuth
URLs. A generic handshake failure does not establish that a sign-in expired.
An explicit `network_policy_denied` means that the invoking execution context
blocked the endpoint; use that product's supported approval or policy-management
path for HTTPS to `nicolass-mac-mini.tail6333e8.ts.net:443`. If the host rejects the
command before launch, its tool error is authoritative and the CLI cannot diagnose
it. Do not work around the denial with direct Reminders access, loopback, another
route, or copied credentials. This permission is separate from the Mac's own
network access and each harness's OAuth session. There is no global fleet setting
in this repository that can grant it to a cloud executor.

Malformed arguments are rejected before any connection. If a write request loses
its response, the CLI reports `operation_outcome: unknown`: after authorized access
is restored, read back the target list or exact ID before deciding whether to retry.
It never automatically retries a write. A received response remains authoritative
if only transport shutdown fails; the CLI emits one JSON result and a sanitized
cleanup warning, rather than suggesting the write never happened.


- `~/.local/bin/reminders verify`: real authenticated handshake, exact tool allowlist, and a read of Agent Test; no writes or reminder contents in output.
- `python3.11 clients/verify-native.py`: native connection or registration checks, labeled separately. Raw client output is suppressed.
- `python3.11 clients/verify-codex.py`: native Codex app-server connection, eight-tool discovery, and enabled shared-skill discovery without creating a chat or running a model.
- `.venv/bin/python clients/verify-crud.py`: explicit live test, requiring authorization. Creates one unique reminder in the existing Agent Test list, checks all seven Reminders operations, deletes only its full ID, and verifies absence. Never retry an uncertain creation blindly. An interrupted test records its owned ID privately for scoped recovery.
- `.venv/bin/python -m unittest discover -s clients -p 'test_cli.py'`: offline diagnostics, failed stages, no-network validation, secret suppression, and uncertain-write/cleanup regression coverage.
- `~/.hermes/hermes-agent/.venv/bin/python -m unittest discover -s clients -p 'test_configure.py'`: guards for config preservation, comments, conflicts, symlinks and idempotence.

See [fleet verification](fleet-status.md) for actual tested boundaries. Native registration, tool discovery, a live read, CRUD, and device notification are different tests. UI reloads and cloud configurations are never inferred from files on disk.

For an expired sign-in, run `clients/login.py` on that Mac and approve only the intended client. Do not copy the other Mac's tokens, disable OAuth, or change TCC. For rollback, remove only `apple-reminders` from the affected client, leaving other entries intact; private backups record exact preimages, but should not overwrite later unrelated edits. The existing Claude remote connector and the Mini service do not depend on local harness registrations.

Implementation references: [mcp-remote](https://github.com/punkpeye/mcp-remote), [Codex stdio MCP configuration](https://learn.chatgpt.com/docs/extend/mcp#stdio-servers). Installed native CLI help and configuration parsers were also checked on each Mac.
