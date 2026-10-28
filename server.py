"""MCP server wrapping remindctl for Apple Reminders integration."""

import json
import re
import subprocess
from mcp.server.fastmcp import FastMCP

REMINDCTL = "/opt/homebrew/bin/remindctl"

mcp = FastMCP("remindctl")


def _run(args: list[str]) -> str:
    status = subprocess.run(
        [REMINDCTL, "status", "--json", "--no-input"],
        capture_output=True, text=True, timeout=5,
    )
    if status.returncode != 0 or not json.loads(status.stdout).get("authorized"):
        raise RuntimeError("Reminders access is unavailable in this service context. The owner must authorize it locally; no remote permission prompt was requested.")
    result = subprocess.run(
        [REMINDCTL] + args + ["--no-input"], capture_output=True, text=True, timeout=15,
    )
    if result.returncode != 0:
        raise RuntimeError(f"remindctl failed (exit {result.returncode}): {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout.strip()


def _positional(value: str) -> str:
    """Do not let a positional argument become a remindctl option."""
    if not value.strip() or value.lstrip().startswith("-") or "\x00" in value:
        raise ValueError("Expected nonempty text, not a command-line option")
    return value


def _ids(value: str) -> list[str]:
    values = [part.strip() for part in value.split(",")]
    if not values or any(not re.fullmatch(r"[0-9A-Fa-f][0-9A-Fa-f-]*", part) for part in values):
        raise ValueError("Expected reminder IDs, not command-line options")
    return values


@mcp.tool()
def reminders_show(filter: str = "today", reminder_list: str = "") -> str:
    """Show reminders by filter: today, tomorrow, week, overdue, upcoming, open, completed, all, or YYYY-MM-DD."""
    args = ["show", _positional(filter), "--json"]
    if reminder_list:
        args += ["--list", _positional(reminder_list)]
    return _run(args)


@mcp.tool()
def reminders_search(query: str, reminder_list: str = "") -> str:
    """Search reminders by query string."""
    args = ["search", _positional(query), "--json"]
    if reminder_list:
        args += ["--list", _positional(reminder_list)]
    return _run(args)


@mcp.tool()
def reminders_lists(names: str = "") -> str:
    """Show all reminder lists. Pass comma-separated names to show reminders in specific list(s)."""
    args = ["list"]
    if names:
        args += [_positional(name.strip()) for name in names.split(",")]
    args.append("--json")
    return _run(args)


@mcp.tool()
def reminders_add(title: str, reminder_list: str = "", due: str = "", alarm: str = "",
                  notes: str = "", url: str = "", repeat: str = "", priority: str = "") -> str:
    """Create a new reminder."""
    args = ["add", _positional(title)]
    for flag, val in [("--list", reminder_list), ("--due", due), ("--alarm", alarm),
                      ("--notes", notes), ("--url", url), ("--repeat", repeat),
                      ("--priority", priority)]:
        if val:
            args += [flag, _positional(val)]
    args.append("--json")
    return _run(args)


@mcp.tool()
def reminders_edit(id: str, title: str = "", reminder_list: str = "", due: str = "",
                   clear_due: bool = False, alarm: str = "", clear_alarm: bool = False,
                   notes: str = "", url: str = "", clear_url: bool = False,
                   repeat: str = "", no_repeat: bool = False, priority: str = "") -> str:
    """Edit a reminder by index or ID prefix."""
    identifier = _ids(id)
    if len(identifier) != 1:
        raise ValueError("Edit takes exactly one reminder ID")
    args = ["edit", identifier[0]]
    for flag, val in [("--title", title), ("--list", reminder_list), ("--due", due),
                      ("--alarm", alarm), ("--notes", notes), ("--url", url),
                      ("--repeat", repeat), ("--priority", priority)]:
        if val:
            args += [flag, _positional(val)]
    for flag, val in [("--clear-due", clear_due), ("--clear-alarm", clear_alarm),
                      ("--clear-url", clear_url), ("--no-repeat", no_repeat)]:
        if val:
            args.append(flag)
    args.append("--json")
    return _run(args)


@mcp.tool()
def reminders_complete(ids: str) -> str:
    """Mark reminders as complete. Pass comma-separated indexes or ID prefixes."""
    return _run(["complete"] + _ids(ids) + ["--json"])


@mcp.tool()
def reminders_delete(ids: str) -> str:
    """Delete reminders. Pass comma-separated indexes or ID prefixes."""
    return _run(["delete"] + _ids(ids) + ["--force", "--json"])


if __name__ == "__main__":
    mcp.run()
