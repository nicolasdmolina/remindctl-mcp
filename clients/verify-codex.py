"""Verify the selected MCP server and shared skill using native Codex app-server."""
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import time


def main():
    home = Path.home()
    env = dict(os.environ, PATH=f"{home}/.local/bin:/opt/homebrew/bin:/usr/bin:/bin")
    codex = shutil.which("codex", path=env["PATH"])
    child = subprocess.Popen([codex, "app-server", "--stdio"], cwd=home / "workspace", env=env,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    selector = selectors.DefaultSelector()
    selector.register(child.stdout, selectors.EVENT_READ)
    buffer = b""

    def request(number, method, params):
        nonlocal buffer
        child.stdin.write((json.dumps({"id": number, "method": method, "params": params}) + "\n").encode())
        child.stdin.flush()
        deadline = time.monotonic() + 55
        while time.monotonic() < deadline:
            if b"\n" not in buffer:
                if not selector.select(timeout=1):
                    continue
                block = os.read(child.stdout.fileno(), 65536)
                if not block:
                    raise RuntimeError("App-server closed")
                buffer += block
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                item = json.loads(line)
                if item.get("id") == number:
                    if "error" in item:
                        raise RuntimeError("Native request failed")
                    return item["result"]
        raise TimeoutError("Native request timed out")

    report = {"client": "Codex", "status": "BLOCKED"}
    try:
        request(1, "initialize", {"clientInfo": {"name": "reminders-verifier", "version": "1.0"}, "capabilities": {"experimentalApi": True}})
        child.stdin.write(b'{"method":"initialized"}\n')
        child.stdin.flush()
        result = request(2, "mcpServerStatus/list", {"serverName": "apple-reminders", "detail": "toolsAndAuthOnly"})
        selected = next(item for item in result["data"] if item["name"] == "apple-reminders")
        raw_tools = selected["tools"]
        names = sorted(raw_tools if isinstance(raw_tools, dict) else [t["name"] for t in raw_tools])
        expected = {"reminders_" + n for n in ("show", "search", "lists", "add", "edit", "complete", "delete")} | {"mail_unread"}
        assert set(names) == expected
        skills = request(3, "skills/list", {"cwds": [str(home / "workspace")], "forceReload": True})
        matching = [skill for entry in skills["data"] for skill in entry["skills"] if skill["name"] == "remindctl-mcp" and skill.get("enabled", True)]
        assert matching
        report.update(status="PASS", boundary="native MCP connection and skill discovery", tools=names,
                      skill_paths=sorted({skill["path"] for skill in matching}))
    except Exception:
        report["reason"] = "Native MCP or skill discovery did not pass; raw output suppressed"
    finally:
        selector.close()
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
    path = home / ".local/state/reminders-mcp-client/codex-check.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    path.chmod(0o600)
    print(json.dumps(report))
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
