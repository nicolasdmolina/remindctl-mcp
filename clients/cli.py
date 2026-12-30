"""Portable command adapter and sanitized read-only acceptance probe."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from diagnostics import failure_report, offline_checks

TOOLS = {"reminders_" + name for name in
         ("show", "search", "lists", "add", "edit", "complete", "delete")} | {"mail_unread"}


async def run(args, progress):
    launcher = Path(__file__).resolve().parent / "launch.py"
    params = StdioServerParameters(command="/usr/bin/python3", args=[str(launcher)])
    with open(os.devnull, "w") as quiet:
        async with stdio_client(params, errlog=quiet) as (read, write):
            async with ClientSession(read, write) as client:
                progress["stage"] = "initialize"
                await client.initialize()
                progress["stage"] = "tool_discovery"
                tools = await client.list_tools()
                if {t.name for t in tools.tools} != TOOLS:
                    raise RuntimeError("Unexpected remote tools")
                if args.action == "tools":
                    payload = [t.model_dump(mode="json", exclude_none=True) for t in tools.tools]
                    code = 0
                else:
                    progress.update(stage="tool_request", request_started=True)
                    if args.action == "verify":
                        result = await client.call_tool("reminders_lists", {"names": "Agent Test"})
                        payload = {"initialize": "PASS", "tools": sorted(TOOLS),
                                   "agent_test_read": "BLOCKED" if result.isError else "PASS",
                                   "writes": "NOT RUN"}
                    else:
                        result = await client.call_tool(args.tool, args.parsed_arguments)
                        payload = result.model_dump(mode="json", exclude_none=True)
                    code = 2 if result.isError else 0
                # Keep a verified response if only transport shutdown fails.
                # Emit exactly one JSON result; never turn a confirmed write into
                # an apparently retryable failure because cleanup raised.
                progress.update(stage="cleanup", response=(payload, code))
    return progress["response"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("doctor", help="Offline installation checks; no network, OAuth, or Reminders access")
    sub.add_parser("verify", help="Discover the exact eight tools and read only Agent Test")
    sub.add_parser("tools", help="Show tool names and input schemas")
    call = sub.add_parser("call", help="Call one approved tool; existing user write authority still applies")
    call.add_argument("tool", choices=sorted(TOOLS))
    call.add_argument("--arguments", required=True, help="JSON object; never credentials")
    args = parser.parse_args(argv)
    if args.action == "doctor":
        payload = offline_checks()
        print(json.dumps(payload, indent=2))
        return 0 if payload["status"] == "LOCAL_CHECKS_PASS" else 2
    if args.action == "call":
        # Reject malformed inputs before opening a connection or sign-in flow.
        try:
            args.parsed_arguments = json.loads(args.arguments)
            if not isinstance(args.parsed_arguments, dict):
                raise ValueError()
        except (ValueError, TypeError):
            print(json.dumps({"status": "BLOCKED", "stage": "arguments",
                              "reason": "Arguments must be a valid JSON object.",
                              "operation_outcome": "not_submitted"}))
            return 2
    progress = {"stage": "client_startup", "request_started": False}
    try:
        payload, code = asyncio.run(asyncio.wait_for(run(args, progress), timeout=360))
    except Exception as error:
        if "response" in progress:
            payload, code = progress["response"]
            print("Reminders returned a response, but transport cleanup failed; raw diagnostics suppressed.", file=sys.stderr)
        else:
            print(json.dumps(failure_report(error, progress, getattr(args, "tool", None))))
            return 2
    print(json.dumps(payload, indent=2 if args.action == "tools" else None))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
