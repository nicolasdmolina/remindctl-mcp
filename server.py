"""MCP server wrapping remindctl for Apple Reminders integration."""

import json
import re
import subprocess
import threading
from functools import partial, wraps

import anyio
from anyio.to_thread import run_sync
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

import unread_mail

REMINDCTL = "/opt/homebrew/bin/remindctl"

OWNERSHIP_GUIDANCE = """Reminder ownership uses exact title prefixes, not native tags:
unmarked = Nicky-owned, unavailable for autonomous pickup; [Agent] = for-agent
(mandatory for agent self-reminders); [Agent · Ready] = for-agent + ready-for-agent,
a scoped actionable available task; [Nicky] = explicit human handoff (ordinary
human reminders stay unmarked). Keep School/College/IDG/Personal topic lists.
Readiness never grants extra permission. No automatic pickup runner is enabled:
explicit delegation only until one runner is designated. Only that single designated
runner may pick up ready tasks; there is no atomic claim and notes/rereads are not locks.
Remove Ready when claimed or blocked, retaining [Agent] for agent responsibility.
Hand off with [Nicky] and a precise decision question; complete only verified completion.
Read the target first and preserve existing dates, alarms, notes and URLs unless
explicitly changing them. New agent bookkeeping items have no alarms unless Nicky
explicitly needs notification; do not create human phone alarms for agent bookkeeping.
Do not bulk retag old reminders or change scheduled jobs. These are caller guidance,
not enforced ownership fields or an automatic executor; titles are never auto-prefixed.
"""

mcp = FastMCP("remindctl", instructions=OWNERSHIP_GUIDANCE)


_MUTATION_TOOLS = frozenset({"reminders_add", "reminders_edit", "reminders_complete", "reminders_delete"})
_mutation_lock = anyio.Lock()
_mutation_worker_lock = threading.Lock()


def _serialized_mutation(fn, *args, **kwargs):
    # Also protect against raw asyncio cancellation releasing the async lock
    # while its already dispatched worker is still completing an operation.
    with _mutation_worker_lock:
        return fn(*args, **kwargs)


def _nonblocking_tool(fn):
    """Offload bounded CLI waits; serialize mutations without blocking reads."""
    @wraps(fn)
    async def invoke(*args, **kwargs):
        if fn.__name__ in _MUTATION_TOOLS:
            async with _mutation_lock:
                return await run_sync(partial(_serialized_mutation, fn, *args, **kwargs))
        return await run_sync(partial(fn, *args, **kwargs))

    annotations = None
    if fn.__name__ in ("reminders_show", "mail_unread"):
        annotations = ToolAnnotations(readOnlyHint=True, destructiveHint=False)
    mcp.tool(annotations=annotations)(invoke)
    return fn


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


@_nonblocking_tool
def reminders_show(filter: str = "today", reminder_list: str = "") -> str:
    """Read-only lookup of reminders by filter: today, tomorrow, week, overdue, upcoming, open, completed, all, or YYYY-MM-DD.

    Unmarked titles are Nicky-owned, not available for autonomous pickup. [Agent]
    means agent-owned; [Agent · Ready] means scoped available work, not permission.
    Explicit delegation only until a single pickup runner is designated; no atomic claim.
    """
    args = ["show", _positional(filter), "--json"]
    if reminder_list:
        args += ["--list", _positional(reminder_list)]
    return _run(args)


@_nonblocking_tool
def reminders_search(query: str, reminder_list: str = "") -> str:
    """Search reminders by query string. Title prefixes are not native tags.

    Unmarked = Nicky-owned; [Agent] = agent-owned; [Agent · Ready] = scoped available
    work, never extra permission. No automatic pickup runner is enabled; explicit
    delegation only until a single runner is designated. Notes/rereads are not locks.
    """
    args = ["search", _positional(query), "--json"]
    if reminder_list:
        args += ["--list", _positional(reminder_list)]
    return _run(args)


@_nonblocking_tool
def reminders_lists(names: str = "") -> str:
    """Show all reminder lists. Pass comma-separated names to show reminders in specific list(s).

    Read-only; retain School/College/IDG/Personal topics, not ownership lists.
    Unmarked reminders are Nicky-owned and unavailable for autonomous pickup.
    """
    args = ["list"]
    if names:
        args += [_positional(name.strip()) for name in names.split(",")]
    args.append("--json")
    return _run(args)


@_nonblocking_tool
def reminders_add(title: str, reminder_list: str = "", due: str = "", alarm: str = "",
                  notes: str = "", url: str = "", repeat: str = "", priority: str = "") -> str:
    """Create a new reminder; choose its topic list explicitly.

    Ordinary human titles stay unmarked (Nicky-owned, not for autonomous pickup).
    Agent self-reminders require [Agent]; use [Agent · Ready] only for scoped actionable
    available work, never extra permission. [Nicky] marks an explicit human handoff
    with a precise decision question. These are exact title prefixes, not native tags;
    no auto-prefixing. New agent bookkeeping items have no alarms unless Nicky explicitly
    needs notification. No automatic pickup runner is enabled: explicit delegation only
    until a single runner is designated; no atomic claim or notes/reread locks.
    """
    args = ["add", _positional(title)]
    for flag, val in [("--list", reminder_list), ("--due", due), ("--alarm", alarm),
                      ("--notes", notes), ("--url", url), ("--repeat", repeat),
                      ("--priority", priority)]:
        if val:
            args += [flag, _positional(val)]
    args.append("--json")
    return _run(args)


@_nonblocking_tool
def reminders_edit(id: str, title: str = "", reminder_list: str = "", due: str = "",
                   clear_due: bool = False, alarm: str = "", clear_alarm: bool = False,
                   notes: str = "", url: str = "", clear_url: bool = False,
                   repeat: str = "", no_repeat: bool = False, priority: str = "") -> str:
    """Edit a reminder by index or ID prefix; read first and prefer the full stable ID.

    Preserve existing dates, alarms, notes and URLs unless explicitly changing them.
    Unmarked = Nicky-owned, not for autonomous pickup. Remove Ready when claimed or
    blocked: [Agent · Ready] becomes [Agent] while responsibility stays with the agent.
    Hand off with [Nicky] and a precise decision question. Readiness grants no permission;
    explicit delegation only until a single pickup runner is designated. No atomic claim;
    notes/rereads are not locks. No bulk retagging or scheduled-job changes.
    """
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


@_nonblocking_tool
def reminders_complete(ids: str) -> str:
    """Mark reminders as complete. Pass comma-separated indexes or ID prefixes.

    Read first, prefer full stable IDs, and complete only verified completion.
    Unmarked titles are Nicky-owned; [Agent · Ready] never grants extra permission.
    Blocked agent work stays open as [Agent], or hand off as [Nicky] with a precise
    decision question; do not mark a handoff complete.
    """
    return _run(["complete"] + _ids(ids) + ["--json"])


@_nonblocking_tool
def reminders_delete(ids: str) -> str:
    """Delete reminders. Pass comma-separated indexes or ID prefixes.

    Read first, prefer full stable IDs, and require authorization for deletion.
    Unmarked titles are Nicky-owned; [Agent] and [Agent · Ready] grant no extra
    permission. Never delete or bulk retag reminders merely to migrate ownership.
    """
    return _run(["delete"] + _ids(ids) + ["--force", "--json"])


@_nonblocking_tool
def mail_unread(limit: int = 10, days: int = 7) -> str:
    """Read-only list of unread inbox mail across the owner's signed-in Comail accounts, newest first.

    Returns only sender, subject, time and account, never message text. Cannot open,
    send, move or mark mail. signed_out names accounts whose mail is missing.
    """
    return unread_mail.unread(limit, days)


if __name__ == "__main__":
    mcp.run()
