#!/usr/bin/python3
"""One fixed, authenticated stdio endpoint for every local MCP host."""
import json
import os
from pathlib import Path
import stat
import sys


def client_spec():
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    home = Path.home()
    state = home / ".local/state/reminders-mcp-client"
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = state.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise RuntimeError("Private client state must be an owned directory")
    state.chmod(0o700)
    package = root / "node_modules/mcp-remote"
    if json.loads((package / "package.json").read_text())["version"] != "0.15.2":
        raise RuntimeError("Install the pinned client with npm ci --ignore-scripts")
    node = Path("/opt/homebrew/bin/node")
    if not node.is_file():
        raise RuntimeError("Expected Homebrew Node.js is missing")
    env = {
        "HOME": str(home),
        "PATH": "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "LANG": "en_US.UTF-8",
        "TZ": "America/New_York",
        "MCP_REMOTE_CONFIG_DIR": str(state),
    }
    return [
        str(node), str(package / "dist/proxy.js"),
        "https://nicolass-mac-mini.tail6333e8.ts.net/mcp",
        "--host", "127.0.0.1", "--transport", "http-only",
        "--auth-timeout", "300", "--silent",
        "--static-oauth-client-metadata", "@" + str(root / "oauth-client.json"),
    ], env


def main():
    if len(sys.argv) != 1:
        raise RuntimeError("This launcher accepts no arguments")
    command, env = client_spec()
    # OAuth URLs and transport diagnostics must not enter harness logs.
    fd = os.open(os.devnull, os.O_WRONLY)
    os.dup2(fd, 2)
    os.close(fd)
    os.execve(command[0], command, env)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Reminders client unavailable; check its workspace installation and private OAuth state.", file=sys.stderr)
        raise SystemExit(1)
