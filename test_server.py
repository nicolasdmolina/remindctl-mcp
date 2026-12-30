"""Wrapper tests with synthetic subprocess results; never read/write Reminders."""
import json
import subprocess
import unittest
from unittest.mock import patch
import server


class WrapperTests(unittest.TestCase):
    def authorized(self):
        return subprocess.CompletedProcess([], 0, json.dumps({"authorized": True}), "")

    def run_tool(self, fn, *args, **kwargs):
        with patch.object(server.subprocess, "run", side_effect=[
            self.authorized(), subprocess.CompletedProcess([], 0, "[]", "")
        ]) as call:
            fn(*args, **kwargs)
            self.assertEqual(call.call_args_list[0].args[0],
                             [server.REMINDCTL, "status", "--json", "--no-input"])
            command = call.call_args_list[1].args[0]
            self.assertEqual(command[-1], "--no-input")
            self.assertNotIn("shell", call.call_args_list[1].kwargs)
            return command

    def test_exact_eight_tools(self):
        import asyncio
        tools = asyncio.run(server.mcp.list_tools())
        names = {tool.name for tool in tools}
        self.assertEqual(names, {"reminders_" + name for name in
                                ("show", "search", "lists", "add", "edit", "complete", "delete")} | {"mail_unread"})

    def test_only_show_and_mail_are_marked_read_only(self):
        import asyncio
        tools = asyncio.run(server.mcp.list_tools())
        annotations = {t.name: t.annotations.model_dump(exclude_none=True)
                       for t in tools if t.annotations}
        self.assertEqual(annotations, {
            "reminders_show": {"readOnlyHint": True, "destructiveHint": False},
            "mail_unread": {"readOnlyHint": True, "destructiveHint": False},
        })

    def test_ownership_instructions_and_discovery(self):
        import asyncio
        instructions = server.mcp._mcp_server.create_initialization_options().instructions
        self.assertEqual(instructions, server.OWNERSHIP_GUIDANCE)
        for phrase in ("[Agent]", "[Agent · Ready]", "[Nicky]", "not native tags",
                       "unavailable for autonomous pickup", "mandatory for agent self-reminders",
                       "Readiness never grants extra permission", "explicit delegation only",
                       "single designated", "no atomic claim", "notes/rereads are not locks",
                       "Remove Ready", "precise decision question", "verified completion",
                       "preserve existing dates, alarms, notes and URLs", "no alarms",
                       "Do not bulk retag", "School/College/IDG/Personal"):
            self.assertIn(phrase, instructions)
        tools = {t.name: t for t in asyncio.run(server.mcp.list_tools())}
        for name, tool in tools.items():
            if name != "mail_unread":
                self.assertIn("Nicky-owned", tool.description)
        for name in ("show", "search", "add", "edit"):
            self.assertIn("[Agent · Ready]", tools["reminders_" + name].description)
            self.assertIn("delegation only", tools["reminders_" + name].description)
        self.assertIn("verified completion", tools["reminders_complete"].description)
        self.assertIn("require authorization", tools["reminders_delete"].description)

    def test_titles_are_not_automatically_prefixed_or_scheduled(self):
        for title in ("Human task", "[Agent] Task", "[Agent · Ready] Task", "[Nicky] Decide"):
            with self.subTest(title=title):
                command = self.run_tool(server.reminders_add, title, "Agent Test")
                self.assertEqual(command[2], title)
                self.assertNotIn("--due", command)
                self.assertNotIn("--alarm", command)

    def test_ownership_edit_preserves_unspecified_metadata(self):
        command = self.run_tool(server.reminders_edit, "A1B2", title="[Agent] Task")
        self.assertEqual(command[1:-1], ["edit", "A1B2", "--title", "[Agent] Task", "--json"])

    def test_read_commands(self):
        self.assertEqual(self.run_tool(server.reminders_show, "all", "Agent Test")[1:-1],
                         ["show", "all", "--json", "--list", "Agent Test"])
        self.assertEqual(self.run_tool(server.reminders_search, "test", "Agent Test")[1], "search")
        self.assertEqual(self.run_tool(server.reminders_lists, "Agent Test")[1:-1],
                         ["list", "Agent Test", "--json"])

    def test_add_due_alarm(self):
        command = self.run_tool(server.reminders_add, "Synthetic test", "Agent Test",
                                due="2030-01-01 12:00", alarm="2030-01-01 12:00")
        self.assertIn("--due", command)
        self.assertIn("--alarm", command)
        self.assertIn("Agent Test", command)

    def test_edit_move_is_explicit(self):
        command = self.run_tool(server.reminders_edit, "A1B2-C3D4", title="Edited",
                                reminder_list="Agent Test", clear_due=True)
        self.assertEqual(command[1:3], ["edit", "A1B2-C3D4"])
        self.assertIn("--clear-due", command)
        self.assertIn("Agent Test", command)

    def test_complete_and_delete(self):
        self.assertEqual(self.run_tool(server.reminders_complete, "A1B2,C3D4")[1:4],
                         ["complete", "A1B2", "C3D4"])
        self.assertIn("--force", self.run_tool(server.reminders_delete, "A1B2"))

    def test_flag_injection_rejected_before_execution(self):
        cases = [(server.reminders_lists, ("Agent Test,--delete",), {}),
                 (server.reminders_add, ("--help",), {}),
                 (server.reminders_add, ("test",), {"reminder_list": "--create"}),
                 (server.reminders_show, ("--help",), {}),
                 (server.reminders_search, ("--help",), {}),
                 (server.reminders_edit, ("--clear-due",), {}),
                 (server.reminders_edit, ("A1B2,C3D4",), {}),
                 (server.reminders_complete, ("--",), {}),
                 (server.reminders_delete, ("--all",), {})]
        with patch.object(server.subprocess, "run") as call:
            for fn, args, kwargs in cases:
                with self.subTest(fn=fn.__name__, args=args, kwargs=kwargs):
                    with self.assertRaises(ValueError):
                        fn(*args, **kwargs)
            call.assert_not_called()

    def test_missing_permission_never_runs_operation(self):
        result = subprocess.CompletedProcess([], 0, '{"authorized":false,"status":"not-determined"}', "")
        with patch.object(server.subprocess, "run", return_value=result) as call:
            with self.assertRaisesRegex(RuntimeError, "service context"):
                server.reminders_add("Synthetic test", "Agent Test")
            self.assertEqual(call.call_count, 1)

    def test_cli_error_not_reported_as_success(self):
        with patch.object(server.subprocess, "run", side_effect=[self.authorized(),
             subprocess.CompletedProcess([], 1, "", "test error")]):
            with self.assertRaisesRegex(RuntimeError, "failed"):
                server.reminders_lists("Agent Test")


if __name__ == "__main__":
    unittest.main()
