"""Explicit live acceptance: one owned reminder in the existing Agent Test list."""
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import uuid
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    report = {"time": datetime.now(timezone.utc).isoformat(), "list": "Agent Test", "status": "IN PROGRESS"}
    path = Path.home() / ".local/state/reminders-mcp-client/crud-check.json"
    owned_id = None
    title = "Agent Test fleet " + uuid.uuid4().hex[:10]
    params = StdioServerParameters(command=str(Path.home() / ".local/bin/reminders-mcp"))
    with open(os.devnull, "w") as quiet:
        async with stdio_client(params, errlog=quiet) as (read, write):
            async with ClientSession(read, write) as client:
                async def call(name, arguments):
                    result = await client.call_tool("reminders_" + name, arguments)
                    if result.isError:
                        raise RuntimeError("MCP tool failed; no raw output logged")
                    return json.loads("".join(item.text for item in result.content if hasattr(item, "text")))

                async def owned():
                    items = await call("show", {"filter": "all", "reminder_list": "Agent Test"})
                    return [item for item in items if item.get("id") == owned_id]

                try:
                    await client.initialize()
                    await call("lists", {"names": "Agent Test"})
                    item = await call("add", {"title": title, "reminder_list": "Agent Test", "notes": "Authorized fleet compatibility acceptance test"})
                    owned_id = item["id"]
                    uuid.UUID(owned_id)
                    assert item["listName"] == "Agent Test" and item["title"] == title
                    report["owned_test_id"] = owned_id
                    path.write_text(json.dumps(report, indent=2) + "\n")
                    assert (await owned())[0]["title"] == title
                    await call("edit", {"id": owned_id, "title": title + " edited"})
                    assert (await owned())[0]["title"] == title + " edited"
                    found = await call("search", {"query": title, "reminder_list": "Agent Test"})
                    assert any(item["id"] == owned_id for item in found)
                    await call("complete", {"ids": owned_id})
                    assert (await owned())[0]["isCompleted"] is True
                    deleted = await call("delete", {"ids": owned_id})
                    assert deleted["deleted"] == 1
                    assert await owned() == []
                    report.update(status="PASS", tests=["lists", "add", "show", "edit", "search", "complete", "delete", "absence"], cleanup="PASS")
                except Exception:
                    report.update(status="BLOCKED", cleanup="UNKNOWN; inspect owned ID before any retry", creation_attempted_once=True)
                path.write_text(json.dumps(report, indent=2) + "\n")
                path.chmod(0o600)
                print(json.dumps(report))
                return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    os.umask(0o077)
    try:
        status = asyncio.run(main())
    except Exception:
        print(json.dumps({"status": "BLOCKED", "reason": "Transport failed; raw diagnostics suppressed. Inspect the private owned-ID receipt before retrying."}))
        status = 2
    raise SystemExit(status)
