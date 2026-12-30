"""Real stdio discovery and list-scoped read probe, never a write."""
import asyncio
import json
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    root = Path(__file__).resolve().parent
    params = StdioServerParameters(command=sys.executable, args=[str(root / "server.py")], cwd=str(root))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            tools = await client.list_tools()
            names = {tool.name for tool in tools.tools}
            expected = {"reminders_" + name for name in
                        ("show", "search", "lists", "add", "edit", "complete", "delete")} | {"mail_unread"}
            assert names == expected, names
            print(json.dumps({"stdio_initialize": "PASS", "tool_allowlist": sorted(names)}))
            result = await client.call_tool("reminders_lists", {"names": "Agent Test"})
            if result.isError:
                print(json.dumps({"real_reminders_read": "BLOCKED", "error": [
                    item.text for item in result.content if hasattr(item, "text")]}))
                return 2
            # Do not print reminder contents. This is not a CRUD test.
            print(json.dumps({"real_reminders_read": "PASS", "list": "Agent Test", "writes": "NOT RUN"}))
            return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
