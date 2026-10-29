"""Portable command adapter and sanitized read-only acceptance probe."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

TOOLS = {"reminders_" + name for name in
         ("show", "search", "lists", "add", "edit", "complete", "delete")}


async def run(args):
    launcher = Path(__file__).resolve().parent / "launch.py"
    params = StdioServerParameters(command="/usr/bin/python3", args=[str(launcher)])
    with open(os.devnull, "w") as quiet:
        async with stdio_client(params, errlog=quiet) as (read, write):
            async with ClientSession(read, write) as client:
                await client.initialize()
                tools = await client.list_tools()
                if {t.name for t in tools.tools} != TOOLS:
                    raise RuntimeError("Unexpected remote tools")
                if args.action == "tools":
                    print(json.dumps([t.model_dump(mode="json", exclude_none=True) for t in tools.tools], indent=2))
                    return 0
                if args.action == "verify":
                    result = await client.call_tool("reminders_lists", {"names": "Agent Test"})
                    print(json.dumps({"initialize": "PASS", "tools": sorted(TOOLS),
                                      "agent_test_read": "BLOCKED" if result.isError else "PASS",
                                      "writes": "NOT RUN"}))
                    return 2 if result.isError else 0
                arguments = json.loads(args.arguments)
                if not isinstance(arguments, dict):
                    raise ValueError("Arguments must be a JSON object")
                result = await client.call_tool(args.tool, arguments)
                print(result.model_dump_json(exclude_none=True))
                return 2 if result.isError else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("verify", help="Discover the exact seven tools and read only Agent Test")
    sub.add_parser("tools", help="Show tool names and input schemas")
    call = sub.add_parser("call", help="Call one approved tool; existing user write authority still applies")
    call.add_argument("tool", choices=sorted(TOOLS))
    call.add_argument("--arguments", required=True, help="JSON object; never credentials")
    args = parser.parse_args()
    try:
        return asyncio.run(asyncio.wait_for(run(args), timeout=360))
    except Exception:
        # Nested transport errors can contain OAuth URLs. Keep them out of logs.
        print(json.dumps({"status": "BLOCKED", "reason": "Client startup, authentication, or MCP request failed; raw diagnostics suppressed."}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
