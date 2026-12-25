"""Add only apple-reminders registrations; preserve and back up every preimage."""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import tomllib

NAME = "apple-reminders"
ROOT = Path(__file__).resolve().parent
HOME = Path.home()
LAUNCHER = HOME / ".local/bin/reminders-mcp"
ENTRY = {"command": str(LAUNCHER), "args": []}


def jsonc(text, path=None, value=None):
    data = {"text": text}
    if path is not None:
        data.update(path=path, value=value)
    run = subprocess.run(["/opt/homebrew/bin/node", str(ROOT / "edit-jsonc.mjs")],
                         input=json.dumps(data), text=True, capture_output=True, check=True)
    return json.loads(run.stdout)


def yaml_parse(text):
    python = HOME / ".hermes/hermes-agent/.venv/bin/python"
    run = subprocess.run([str(python), "-c", "import sys,yaml,json; print(json.dumps(yaml.safe_load(sys.stdin.read())))"],
                         input=text, text=True, capture_output=True, check=True)
    return json.loads(run.stdout)


def get_path(data, path):
    for key in path:
        if not isinstance(data, dict):
            raise RuntimeError("Expected mapping in client config")
        data = data.get(key, {})
    return data


def set_path(data, path, value):
    for key in path[:-1]:
        data = data.setdefault(key, {})
    data[path[-1]] = value


def candidates():
    targets = [
        ("Claude Code", ".claude.json", "json", ["mcpServers"], dict(ENTRY, type="stdio")),
        ("Codex", ".codex/config.toml", "toml", ["mcp_servers"], ENTRY),
        ("Grok", ".grok/config.toml", "toml", ["mcp_servers"], dict(ENTRY, enabled=True)),
        ("Hermes default", ".hermes/config.yaml", "yaml", ["mcp_servers"], dict(ENTRY, timeout=60, connect_timeout=30)),
        ("Cursor", ".cursor/mcp.json", "json", ["mcpServers"], ENTRY),
        ("Antigravity CLI/IDE", ".gemini/config/mcp_config.json", "json", ["mcpServers"], ENTRY),
        ("Pi", ".pi/agent/mcp.json", "json", ["mcpServers"], ENTRY),
    ]
    if shutil.which("gemini", path="/opt/homebrew/bin:" + str(HOME / ".local/bin")):
        targets.append(("Gemini", ".gemini/settings.json", "json", ["mcpServers"], ENTRY))
    opencode = HOME / ".config/opencode/opencode.jsonc"
    if not opencode.exists():
        opencode = opencode.with_suffix(".json")
    if opencode.exists():
        targets.append(("OpenCode", str(opencode.relative_to(HOME)), "json", ["mcp"],
                        {"type": "local", "command": [str(LAUNCHER)], "enabled": True, "timeout": 60000}))
    if shutil.which("openhands", path=str(HOME / ".local/bin") + ":/opt/homebrew/bin"):
        targets.append(("OpenHands", ".openhands/mcp.json", "json", ["mcpServers"], dict(ENTRY, transport="stdio")))
    # Existing optional clients only; no installation or activation of agent apps.
    if (HOME / ".config/devin/mcp_config.json").exists():
        targets.append(("Devin config", ".config/devin/mcp_config.json", "json", ["mcpServers"], ENTRY))
    return targets


def prepare(name, relative, fmt, section, entry):
    path = HOME / relative
    if path.is_symlink():
        raise RuntimeError("Refusing to replace a symlinked config")
    before = path.read_bytes() if path.exists() else None
    text = before.decode() if before else ("{}\n" if fmt == "json" else "")
    parse = (lambda s: jsonc(s)["value"]) if fmt == "json" else tomllib.loads if fmt == "toml" else yaml_parse
    old = parse(text) or {}
    existing = get_path(old, section).get(NAME)
    if existing is not None and existing != entry:
        raise RuntimeError(f"Conflicting {NAME} entry for {name}; refusing replacement")
    if existing == entry:
        return name, path, before, before, path.stat().st_mode & 0o777
    expected = copy.deepcopy(old)
    set_path(expected, section + [NAME], entry)
    if fmt == "json":
        after = jsonc(text, section + [NAME], entry)["text"]
    elif fmt == "toml":
        fields = "\n".join(f"{k} = {json.dumps(v)}" for k, v in entry.items())
        after = text.rstrip() + f"\n\n[{section[0]}.{NAME}]\n{fields}\n"
    else:
        block = f"  {NAME}:\n" + "".join(f"    {k}: {json.dumps(v)}\n" for k, v in entry.items())
        match = re.search(r"^mcp_servers:[ \t]*\n", text, re.M)
        if match:
            after = text[:match.end()] + block + text[match.end():]
        elif "mcp_servers" not in old:
            after = text.rstrip() + "\nmcp_servers:\n" + block
        else:
            raise RuntimeError("Unsupported inline Hermes MCP mapping; no write performed")
    if parse(after) != expected:
        raise RuntimeError(f"Unrelated settings changed for {name}; refusing write")
    return name, path, before, after.encode(), path.stat().st_mode & 0o777 if path.exists() else 0o600


def atomic_write(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".reminders-", dir=path.parent)
    with os.fdopen(fd, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.chmod(temp, mode)
    os.replace(temp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    plans = [prepare(*item) for item in candidates()]
    wrappers = {
        LAUNCHER: f"#!/bin/sh\nexec /usr/bin/python3 {shlex.quote(str(ROOT / 'launch.py'))}\n",
        HOME / ".local/bin/reminders": f"#!/bin/sh\nexec {shlex.quote(str(ROOT.parent / '.venv/bin/python'))} -E {shlex.quote(str(ROOT / 'cli.py'))} \"$@\"\n",
    }
    for path, content in wrappers.items():
        before = path.read_bytes() if path.exists() else None
        if path.is_symlink() or (before is not None and before != content.encode()):
            raise RuntimeError("Conflicting launcher; refusing replacement")
        plans.append((path.name, path, before, content.encode(), 0o700))
    backup = HOME / ".local/state/reminders-mcp-client" / ("backup-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    report = []
    for name, path, before, after, mode in plans:
        changed = before != after
        if args.apply and changed:
            if (path.read_bytes() if path.exists() else None) != before:
                raise RuntimeError("Concurrent config edit detected; refusing write")
            if before is not None:
                saved = backup / path.relative_to(HOME)
                saved.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                saved.write_bytes(before)
                saved.chmod(0o600)
            atomic_write(path, after, mode)
            if path.read_bytes() != after:
                raise RuntimeError("Config readback mismatch")
        report.append({"client": name, "path": str(path), "changed": changed,
                       "applied": args.apply, "unrelated_settings_preserved": True,
                       "preimage_sha256": hashlib.sha256(before).hexdigest() if before is not None else None,
                       "result_sha256": hashlib.sha256(after).hexdigest()})
    if args.apply:
        state = HOME / ".local/state/reminders-mcp-client"
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        atomic_write(state / "registrations.json", (json.dumps(report, indent=2) + "\n").encode(), 0o600)
    print(json.dumps({"registrations": report, "backup": str(backup) if args.apply else None}, indent=2))


if __name__ == "__main__":
    main()
