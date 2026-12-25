# Reminder ownership rollout

The authoritative convention is [the shared skill](../SKILL.md), which also routes every local harness to the existing authenticated client. The workspace `AGENTS.md`, and runtime instruction files whose harness cannot see the skill, carry one pointer line with the decisive ownership boundary (unmarked reminders are Nicky's; only `[Agent]` items are agent work).

## Operating boundary

This is an instruction rollout, not a queue service deployment. No automatic pickup runner is enabled. Only explicitly delegated work may be executed until Nicky designates a single runner. Ready is availability, not permission. A notes claim plus reread is not an atomic lock or a safe competing-consumer protocol.

Ordinary unmarked reminders remain Nicky-owned. Agent self-followups require `[Agent]`; available actionable items use `[Agent · Ready]`. Claim or block removes Ready. `[Nicky]` identifies a specific human decision handoff. These title markers are not native tags. Keep topic lists and existing reminder metadata; do not infer ownership in bulk or retag old tasks. New agent-owned reminders must not silently create alarms. Consult the current schema and verify the resulting fields; if silence cannot be guaranteed, do not create the item.

## Deployment and verification

Both workspace manuals are patched in place, not copied across machines. Existing per-harness rules and machine-specific differences are preserved. Existing shared skill symlinks are reused. Hermes changes apply only to the default profile. Private preimages stay on their originating machine at `~/.local/state/reminders-mcp-client/ownership-rollout-backups/`; do not copy config backups or credentials between Macs.

Restart or open fresh harness sessions to load changed instructions. Files on disk, MCP registration, native instruction behavior, GUI loading, and cloud behavior are separate verification boundaries. The detailed per-surface evidence is in the Mini checkout at `.scratch/ownership-rollout/fleet-report.md`. GUI/cloud behavior is not established by local file verification. No new cloud sync, provider, integration, cron, reminder write, or service restart is part of this instruction rollout. Existing Gemini remains retired; its shared Antigravity instruction file can be updated without activating Gemini.

The prior [fleet status](fleet-status.md) records earlier connection/CRUD tests, not acceptance of this ownership rollout. In particular, its historical Gemini connection result does not authorize running or re-enabling that client now.
