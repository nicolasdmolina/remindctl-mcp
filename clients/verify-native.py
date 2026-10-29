"""Bounded native discovery checks; suppress unrelated configuration and diagnostics."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess

HOME = Path.home()
ENV = dict(os.environ, PATH=f"{HOME}/.local/bin:/opt/homebrew/bin:/usr/bin:/bin")
NAME = "apple-reminders"


def check(spec):
    name, command, kind, test = spec
    executable = shutil.which(command[0], path=ENV["PATH"])
    if not executable:
        return {"client": name, "status": "UNAVAILABLE", "boundary": kind}
    try:
        run = subprocess.run([executable] + command[1:], env=ENV, cwd=HOME / "workspace",
                             capture_output=True, text=True, timeout=70)
        output = run.stdout + run.stderr
        passed = run.returncode == 0 and test(output)
        return {"client": name, "status": "PASS" if passed else "BLOCKED",
                "boundary": kind, "exit_code": run.returncode}
    except Exception:
        return {"client": name, "status": "BLOCKED", "boundary": kind, "reason": "Timeout or parse error; raw output suppressed"}


def main():
    checks = [
        ("Claude Code", ["claude", "mcp", "get", NAME], "native connection", lambda s: "Connected" in s),
        ("Codex", ["codex", "mcp", "get", NAME], "native registration", lambda s: "enabled: true" in s and str(HOME / ".local/bin/reminders-mcp") in s),
        ("Grok", ["grok", "mcp", "doctor", NAME, "--json"], "native connection", lambda s: json.loads(s).get("healthy_count") == 1),
        ("Hermes default", ["hermes", "mcp", "test", NAME], "native connection and seven tools", lambda s: "Tools discovered: 7" in s),
        ("Pi", ["pi", "mcp", "list", "--json"], "native connection", lambda s: NAME in s and "reminders_lists" in s),
        ("Antigravity CLI", ["agy", "mcp", "list"], "native registration", lambda s: NAME in s),
    ]
    if shutil.which("gemini", path=ENV["PATH"]):
        checks.append(("Gemini", ["gemini", "mcp", "list"], "native connection", lambda s: any(NAME in line and "Connected" in line for line in s.splitlines())))
    if shutil.which("opencode", path=ENV["PATH"]):
        checks.append(("OpenCode", ["opencode", "mcp", "list"], "native connection", lambda s: any(NAME in line and "connected" in line.lower() for line in s.splitlines())))
    if shutil.which("openhands", path=ENV["PATH"]):
        checks.append(("OpenHands", ["openhands", "mcp", "get", NAME], "native registration", lambda s: NAME in s and str(HOME / ".local/bin/reminders-mcp") in s))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, checks))
    path = HOME / ".local/state/reminders-mcp-client/native-checks.json"
    path.write_text(json.dumps(results, indent=2) + "\n")
    path.chmod(0o600)
    print(json.dumps(results, indent=2))
    return int(any(r["status"] == "BLOCKED" for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
