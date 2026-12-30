"""Synthetic real-SDK dispatch regression; never accesses Apple Reminders."""
import asyncio
import json
import subprocess
import time
import unittest
from unittest.mock import patch
import server


class ResponsivenessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import anyio
        import threading
        self.lock_patch = patch.object(server, '_mutation_lock', anyio.Lock())
        self.worker_lock_patch = patch.object(server, '_mutation_worker_lock', threading.Lock())
        self.lock_patch.start()
        self.worker_lock_patch.start()
        self.addCleanup(self.lock_patch.stop)
        self.addCleanup(self.worker_lock_patch.stop)

    async def test_mutations_are_serialized_but_reads_remain_responsive(self):
        import threading
        guard = threading.Lock()
        active = maximum = mutations = 0
        def fake_run(command, **kwargs):
            nonlocal active, maximum, mutations
            if command[1] == 'status':
                return subprocess.CompletedProcess(command, 0, '{"authorized":true}', '')
            if command[1] != 'list':
                with guard:
                    active += 1
                    maximum = max(maximum, active)
                    mutations += 1
                time.sleep(0.1)
                with guard:
                    active -= 1
            return subprocess.CompletedProcess(command, 0, '[]', '')
        operations = [('reminders_add', {'title': 'Synthetic'}),
                      ('reminders_edit', {'id': 'A1B2', 'title': 'Synthetic'}),
                      ('reminders_complete', {'ids': 'A1B2'}),
                      ('reminders_delete', {'ids': 'A1B2'})]
        with patch.object(server.subprocess, 'run', side_effect=fake_run):
            tasks = [asyncio.create_task(server.mcp.call_tool(n, a)) for n, a in operations]
            await asyncio.sleep(0.03)
            started = time.monotonic()
            await server.mcp.call_tool('reminders_lists', {'names': 'Synthetic'})
            read_elapsed = time.monotonic() - started
            await asyncio.gather(*tasks)
        self.assertEqual(maximum, 1)
        self.assertEqual(mutations, 4)
        self.assertLess(read_elapsed, 0.15)

    async def test_cancelled_queued_mutation_never_executes(self):
        await self._cancellation_case(cancel_running=False)

    async def test_running_cancellation_cannot_overlap_next_mutation(self):
        await self._cancellation_case(cancel_running=True)

    async def _cancellation_case(self, cancel_running):
        import threading
        entered = threading.Event()
        release = threading.Event()
        guard = threading.Lock()
        active = maximum = mutations = 0
        def fake_run(command, **kwargs):
            nonlocal active, maximum, mutations
            if command[1] == 'status':
                return subprocess.CompletedProcess(command, 0, '{"authorized":true}', '')
            with guard:
                mutations += 1
                active += 1
                maximum = max(maximum, active)
                first = mutations == 1
            if first:
                entered.set()
                release.wait(2)
            with guard:
                active -= 1
            return subprocess.CompletedProcess(command, 0, '[]', '')
        async def mutate():
            return await server.mcp.call_tool('reminders_add', {'title': 'Synthetic'})
        with patch.object(server.subprocess, 'run', side_effect=fake_run):
            first = asyncio.create_task(mutate())
            try:
                async with asyncio.timeout(1):
                    while not entered.is_set():
                        await asyncio.sleep(0.005)
                second = asyncio.create_task(mutate())
                await asyncio.sleep(0.03)
                cancelled = first if cancel_running else second
                cancelled.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await cancelled
                await asyncio.sleep(0.03)
                self.assertEqual(mutations, 1)
            finally:
                release.set()
            await asyncio.gather(first, second, return_exceptions=True)
        self.assertEqual(maximum, 1)
        self.assertEqual(mutations, 2 if cancel_running else 1)

    async def test_mutation_error_releases_lock_without_retry(self):
        operations = []
        def fake_run(command, **kwargs):
            if command[1] == 'status':
                return subprocess.CompletedProcess(command, 0, '{"authorized":true}', '')
            operations.append(command[1])
            return subprocess.CompletedProcess(command, 1 if len(operations) == 1 else 0, '[]', 'synthetic error')
        from mcp.server.fastmcp.exceptions import ToolError
        with patch.object(server.subprocess, 'run', side_effect=fake_run):
            with self.assertRaises(ToolError):
                await server.mcp.call_tool('reminders_add', {'title': 'Synthetic'})
            await server.mcp.call_tool('reminders_complete', {'ids': 'A1B2'})
        self.assertEqual(operations, ['add', 'complete'])

    async def test_slow_read_does_not_block_independent_read(self):
        def fake_run(command, **kwargs):
            if command[1] == 'status':
                return subprocess.CompletedProcess(command, 0, '{"authorized":true}', '')
            if command[1:3] == ['list', 'Synthetic Slow']:
                time.sleep(0.4)
            return subprocess.CompletedProcess(command, 0, '[]', '')

        with patch.object(server.subprocess, 'run', side_effect=fake_run):
            started = time.monotonic()
            slow = asyncio.create_task(server.mcp.call_tool('reminders_lists', {'names': 'Synthetic Slow'}))
            await asyncio.sleep(0.03)
            fast = await server.mcp.call_tool('reminders_lists', {'names': 'Synthetic Fast'})
            fast_elapsed = time.monotonic() - started
            await slow
        self.assertLess(fast_elapsed, 0.2, 'A slow subprocess blocked an unrelated MCP call')
        self.assertIsNotNone(fast)

    async def test_stdio_transport_remains_responsive(self):
        import os
        from pathlib import Path
        import sys
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        fixture = '''
import server, subprocess, time

def fake_run(command, **kwargs):
    if command[1] == 'status':
        return subprocess.CompletedProcess(command, 0, '{"authorized":true}', '')
    if command[1:3] == ['list', 'Synthetic Slow']:
        time.sleep(0.4)
    return subprocess.CompletedProcess(command, 0, '[]', '')
server.subprocess.run = fake_run
server.mcp.run()
'''
        params = StdioServerParameters(command=sys.executable, args=['-E', '-c', fixture],
                                       cwd=str(Path(__file__).resolve().parent))
        with open(os.devnull, 'w') as quiet:
            async with stdio_client(params, errlog=quiet) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    started = time.monotonic()
                    slow = asyncio.create_task(client.call_tool('reminders_lists', {'names': 'Synthetic Slow'}))
                    await asyncio.sleep(0.03)
                    fast = await client.call_tool('reminders_lists', {'names': 'Synthetic Fast'})
                    fast_elapsed = time.monotonic() - started
                    result = await slow
                    self.assertFalse(fast.isError)
                    self.assertFalse(result.isError)
                    self.assertLess(fast_elapsed, 0.2)

    async def test_registered_timeout_remains_tool_error_without_retry(self):
        calls = []
        def fake_run(command, **kwargs):
            calls.append(command)
            if command[1] == 'status':
                return subprocess.CompletedProcess(command, 0, '{"authorized":true}', '')
            raise subprocess.TimeoutExpired(command, 15)
        with patch.object(server.subprocess, 'run', side_effect=fake_run):
            from mcp.server.fastmcp.exceptions import ToolError
            with self.assertRaises(ToolError):
                await server.mcp.call_tool('reminders_lists', {'names': 'Synthetic Slow'})
        self.assertEqual(len(calls), 2)

    async def test_registered_schema_and_description_unchanged(self):
        tools = await server.mcp.list_tools()
        self.assertEqual(len(tools), 8)
        tool = next(t for t in tools if t.name == 'reminders_lists')
        self.assertEqual(set(tool.inputSchema['properties']), {'names'})
        self.assertIn('Read-only', tool.description)


if __name__ == '__main__':
    unittest.main()
