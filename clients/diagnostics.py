"""Offline installation checks and fixed, secret-free failure descriptions.

Never read OAuth caches or serialize exception messages, environment values,
request arguments, or raw transport diagnostics. This module performs no network
requests and does not change permissions or configuration.
"""
import errno
import json
import os
from pathlib import Path
import stat

ENDPOINT = "https://nicolass-mac-mini.tail6333e8.ts.net/mcp"
PINNED_REMOTE_VERSION = "0.15.2"
WRITE_TOOLS = frozenset({"reminders_add", "reminders_edit", "reminders_complete", "reminders_delete"})


def offline_checks(root=None, home=None, node=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parent
    home = Path(home) if home is not None else Path.home()
    node = Path(node) if node is not None else Path("/opt/homebrew/bin/node")
    checks = []

    def record(name, passed, remedy):
        item = {"check": name, "status": "PASS" if passed else "BLOCKED"}
        if not passed:
            item["next_step"] = remedy
        checks.append(item)

    for name, path in [("transport_launcher", root / "launch.py"),
                       ("public_client_metadata", root / "oauth-client.json"),
                       ("proxy_entrypoint", root / "node_modules/mcp-remote/dist/proxy.js")]:
        record(name, path.is_file() and os.access(path, os.R_OK),
               "Restore the shared client installation using clients/README.md.")
    record("node_executable", node.is_file() and os.access(node, os.X_OK),
           "Restore the expected Homebrew Node installation.")
    try:
        version = json.loads((root / "node_modules/mcp-remote/package.json").read_text())["version"]
        pinned = version == PINNED_REMOTE_VERSION
    except (OSError, ValueError, KeyError, TypeError):
        pinned = False
    record("pinned_transport", pinned,
           "From the repository, run npm ci --prefix clients --ignore-scripts --no-fund.")
    state = home / ".local/state/reminders-mcp-client"
    try:
        info = state.lstat()
        private = (stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
                   and stat.S_IMODE(info.st_mode) == 0o700)
        record("private_state_directory", private,
               "Ask the owner to review the client state directory; do not copy tokens or reset permissions automatically.")
    except FileNotFoundError:
        checks.append({"check": "private_state_directory", "status": "NOT_INITIALIZED",
                       "next_step": "Follow the per-machine installation and authorized sign-in instructions."})
    except OSError:
        record("private_state_directory", False, "Ask the owner to review local access to client state.")
    passed = all(item["status"] == "PASS" for item in checks)
    return {"status": "LOCAL_CHECKS_PASS" if passed else "LOCAL_CHECKS_BLOCKED",
            "checks": checks, "endpoint": ENDPOINT,
            "network": "NOT RUN", "authentication": "NOT RUN", "reminders_access": "NOT RUN",
            "writes": "NOT RUN",
            "next_step": "Local checks do not prove service access. Check this execution context's HTTPS policy for the endpoint, then use reminders verify when permitted. Do not reset OAuth or change macOS permissions based on a generic connection error."}


def _exceptions(exc):
    """Walk nested exceptions without emitting their untrusted messages."""
    seen = set()
    pending = [exc]
    while pending and len(seen) < 100:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        yield current
        pending.extend(getattr(current, "exceptions", ()))
        if current.__cause__ is not None:
            pending.append(current.__cause__)
        elif current.__context__ is not None:
            pending.append(current.__context__)


def failure_kind(exc):
    kinds = set()
    for error in _exceptions(exc):
        # Matching only; exception contents, including OAuth URLs, never leave
        # this function. A network policy denial is distinct from OAuth failure.
        message = str(error).lower()
        if "network access to" in message and "blocked by policy" in message:
            kinds.add("network_policy_denied")
        elif isinstance(error, PermissionError):
            kinds.add("local_permission_denied")
        elif isinstance(error, FileNotFoundError):
            kinds.add("local_dependency_missing")
        elif isinstance(error, TimeoutError):
            kinds.add("timeout")
        elif isinstance(error, OSError) and error.errno in {
                errno.ECONNREFUSED, errno.ECONNRESET, errno.ENETUNREACH,
                errno.EHOSTUNREACH, errno.ETIMEDOUT}:
            kinds.add("network_unavailable")
    for kind in ("network_policy_denied", "local_permission_denied",
                 "local_dependency_missing", "timeout", "network_unavailable"):
        if kind in kinds:
            return kind
    return "transport_or_protocol_failure"


def failure_report(exc, progress, tool=None):
    kind = failure_kind(exc)
    stage = progress.get("stage", "client_startup")
    # Stage values are our constants, never content from a remote exception.
    if stage not in {"client_startup", "initialize", "tool_discovery", "tool_request", "cleanup", "arguments"}:
        stage = "client_startup"
    pending_write = tool in WRITE_TOOLS and progress.get("request_started", False)
    if pending_write:
        next_step = "The write may have completed. After access is restored, read back the target list or exact reminder ID before any retry. Never retry an uncertain creation blindly."
    elif kind == "network_policy_denied":
        next_step = "The execution policy blocked the Reminders HTTPS endpoint. Stop and use the supported approval or policy-management path. Do not bypass the restriction, change routes, or reset OAuth."
    else:
        next_step = "Run reminders doctor for offline installation checks. Check this execution context's endpoint access before considering OAuth recovery; a failed handshake does not prove credentials expired."
    return {"status": "BLOCKED", "stage": stage, "failure_kind": kind,
            "reason": "The client did not receive a verified result; raw diagnostics suppressed.",
            "operation_outcome": "unknown" if pending_write else "unconfirmed" if progress.get("request_started", False) else "not_submitted",
            "next_step": next_step}
