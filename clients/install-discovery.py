"""Install shared skill pointers and workspace discovery without copying private state."""
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil

HOME = Path.home()
WORKSPACE = HOME / "workspace"
ROOT = WORKSPACE / "tools/remindctl-mcp"
BACKUP = HOME / ".local/state/reminders-mcp-client" / ("discovery-backup-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))


def update(path, transform):
    before = path.read_bytes()
    after = transform(before.decode()).encode()
    if before == after:
        return
    saved = BACKUP / path.relative_to(HOME)
    saved.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    saved.write_bytes(before)
    saved.chmod(0o600)
    if path.read_bytes() != before:
        raise RuntimeError("Concurrent discovery edit; refusing overwrite")
    path.write_bytes(after)
    if path.read_bytes() != after:
        raise RuntimeError("Discovery readback mismatch")
    print("updated", path)


def main():
    os.umask(0o077)
    if not (ROOT / "SKILL.md").is_file():
        raise RuntimeError("Copy and verify the workspace source first")
    for relative in [".agents/skills", ".claude/skills", ".codex/skills"]:
        link = HOME / relative / "remindctl-mcp"
        if link.exists() or link.is_symlink():
            if link.resolve() != ROOT:
                raise RuntimeError("Existing skill has a different owner; refusing replacement")
        else:
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(ROOT, target_is_directory=True)
        assert (link / "SKILL.md").resolve() == ROOT / "SKILL.md"
        print("verified skill link", link)

    entry = "- [`remindctl-mcp/`](remindctl-mcp/) — shared Apple Reminders MCP source and authenticated client for both Macs; [usage and verification](remindctl-mcp/clients/README.md). Credentials remain machine-local.\n"
    update(WORKSPACE / "tools/README.md", lambda s: s if "[`remindctl-mcp/`]" in s else s.replace("## Current tools\n", "## Current tools\n\n" + entry))
    update(WORKSPACE / "docs/agents/tool-discovery.md", lambda s: s.replace(
        "| Personal tasks/reminders | Workspace `AGENTS.md`, installed personal-task/reminders skill | Use Apple Reminders, not a new workspace TODO system. |",
        "| Personal tasks/reminders | `tools/remindctl-mcp/SKILL.md` | Use the shared `apple-reminders` MCP tools or `~/.local/bin/reminders` CLI from either Mac. See `tools/remindctl-mcp/clients/README.md` for setup and actual verification. |"))
    pointer = "For access from any local harness on either Mac, read `tools/remindctl-mcp/SKILL.md`. Prefer the shared `apple-reminders` MCP tools or `~/.local/bin/reminders`; the Mini service owns Reminders permission.\n\n"
    def add_pointer(text):
        if pointer.strip() in text:
            return text
        for heading in ["## Personal to-do list\n\n", "## Personal to-do and task management\n\n", "## Personal To-Do & Task Management\n\n"]:
            if heading in text:
                return text.replace(heading, heading + pointer, 1)
        raise RuntimeError("Personal task section not found")
    update(WORKSPACE / "AGENTS.md", add_pointer)
    # Preserve the existing direct-remindctl skill, but route fleet work to one owner.
    old_skill = HOME / ".hermes/skills/apple/apple-reminders/SKILL.md"
    if old_skill.is_file():
        prefix = "For normal reminder work on this fleet, first read `~/workspace/tools/remindctl-mcp/SKILL.md` and use the authenticated shared tools or `~/.local/bin/reminders`. The direct `remindctl` instructions below are for explicitly authorized local administration when that route is needed.\n\n"
        update(old_skill, lambda s: s if prefix.strip() in s else s.replace("# Apple Reminders\n\n", "# Apple Reminders\n\n" + prefix, 1))


if __name__ == "__main__":
    main()
