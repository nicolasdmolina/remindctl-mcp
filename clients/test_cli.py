"""Offline regression coverage. No real transport, OAuth cache, or Reminders writes."""
from contextlib import asynccontextmanager, redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import cli
from diagnostics import failure_report, offline_checks

SECRET = "synthetic-private-value-never-emit"


class FakeTool:
    def __init__(self, name):
        self.name = name
    def model_dump(self, **kwargs):
        return {"name": self.name}


class FakeResult:
    isError = False
    def model_dump(self, **kwargs):
        return {"isError": False, "content": [{"type": "text", "text": "synthetic result"}]}


class FakeClient:
    def __init__(self):
        self.calls = []
        self.fail_at = None
        self.result = FakeResult()
    async def __aenter__(self):
        return self
    async def __aexit__(self, *_):
        if self.fail_at == "cleanup":
            raise RuntimeError(SECRET)
    async def initialize(self):
        if self.fail_at == "initialize":
            raise RuntimeError(SECRET)
    async def list_tools(self):
        if self.fail_at == "tool_discovery":
            raise RuntimeError(SECRET)
        result = type("Discovery", (), {})()
        result.tools = [FakeTool(name) for name in cli.TOOLS]
        if self.fail_at == "unexpected_tools":
            result.tools.append(FakeTool("unexpected"))
        return result
    async def call_tool(self, name, args):
        self.calls.append((name, args))
        if self.fail_at == "tool_request":
            raise TimeoutError(SECRET)
        return self.result


@asynccontextmanager
async def fake_transport(*args, **kwargs):
    yield object(), object()


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient()
        self.transport = patch.object(cli, "stdio_client", fake_transport)
        self.session = patch.object(cli, "ClientSession", lambda *_: self.client)
        self.transport.start()
        self.session.start()
        self.addCleanup(self.transport.stop)
        self.addCleanup(self.session.stop)
    def invoke(self, args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(args)
        self.assertNotIn(SECRET, out.getvalue() + err.getvalue())
        return code, json.loads(out.getvalue()), err.getvalue()
    def test_verify_reads_only_test_list(self):
        code, payload, _ = self.invoke(["verify"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["agent_test_read"], "PASS")
        self.assertEqual(self.client.calls, [("reminders_lists", {"names": "Agent Test"})])
    def test_verify_with_installed_sdk_result(self):
        from mcp.types import CallToolResult
        self.client.result = CallToolResult(content=[], isError=False)
        code, payload, _ = self.invoke(["verify"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["agent_test_read"], "PASS")
    def test_call_with_installed_sdk_error_result(self):
        from mcp.types import CallToolResult
        self.client.result = CallToolResult(content=[], isError=True)
        code, payload, _ = self.invoke(["call", "reminders_lists", "--arguments", '{}'])
        self.assertEqual(code, 2)
        self.assertTrue(payload["isError"])
    def test_tools_no_calls(self):
        code, payload, _ = self.invoke(["tools"])
        self.assertEqual(code, 0)
        self.assertEqual({item["name"] for item in payload}, cli.TOOLS)
        self.assertEqual(self.client.calls, [])
    def test_valid_write_once(self):
        code, payload, _ = self.invoke(["call", "reminders_add", "--arguments", '{"title":"synthetic"}'])
        self.assertEqual(code, 0)
        self.assertFalse(payload["isError"])
        self.assertEqual(self.client.calls, [("reminders_add", {"title": "synthetic"})])
    def test_malformed_json_never_connects(self):
        with patch.object(cli, "stdio_client", side_effect=AssertionError("must not connect")):
            code, payload, _ = self.invoke(["call", "reminders_add", "--arguments", SECRET])
        self.assertEqual(code, 2)
        self.assertEqual(payload["operation_outcome"], "not_submitted")
    def test_nonobject_json_never_connects(self):
        with patch.object(cli, "stdio_client", side_effect=AssertionError("must not connect")):
            code, payload, _ = self.invoke(["call", "reminders_add", "--arguments", '[]'])
        self.assertEqual(code, 2)
        self.assertEqual(payload["stage"], "arguments")
    def test_handshake_failure_does_not_claim_expired_auth(self):
        self.client.fail_at = "initialize"
        code, payload, _ = self.invoke(["verify"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["stage"], "initialize")
        self.assertEqual(payload["operation_outcome"], "not_submitted")
        self.assertNotIn("authentication_failed", json.dumps(payload))
    def test_discovery_failure_stage(self):
        self.client.fail_at = "tool_discovery"
        code, payload, _ = self.invoke(["verify"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["stage"], "tool_discovery")
    def test_unexpected_tools_fail_closed(self):
        self.client.fail_at = "unexpected_tools"
        code, payload, _ = self.invoke(["verify"])
        self.assertEqual(code, 2)
        self.assertEqual(self.client.calls, [])
    def test_uncertain_create_never_retries(self):
        self.client.fail_at = "tool_request"
        code, payload, _ = self.invoke(["call", "reminders_add", "--arguments", '{}'])
        self.assertEqual(code, 2)
        self.assertEqual(payload["operation_outcome"], "unknown")
        self.assertEqual(payload["failure_kind"], "timeout")
        self.assertIn("Never retry", payload["next_step"])
        self.assertEqual(len(self.client.calls), 1)
    def test_read_failure_is_not_a_write(self):
        self.client.fail_at = "tool_request"
        code, payload, _ = self.invoke(["verify"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["operation_outcome"], "unconfirmed")
    def test_cleanup_preserves_confirmed_response(self):
        self.client.fail_at = "cleanup"
        code, payload, warning = self.invoke(["call", "reminders_add", "--arguments", '{}'])
        self.assertEqual(code, 0)
        self.assertFalse(payload["isError"])
        self.assertIn("cleanup failed", warning)
        self.assertEqual(len(self.client.calls), 1)
    def test_error_result_stays_error(self):
        self.client.result.isError = True
        code, payload, _ = self.invoke(["verify"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["agent_test_read"], "BLOCKED")
    def test_doctor_never_connects(self):
        with patch.object(cli, "stdio_client", side_effect=AssertionError("must not connect")), patch.object(cli, "offline_checks", return_value={"status": "LOCAL_CHECKS_PASS"}):
            code, _, _ = self.invoke(["doctor"])
        self.assertEqual(code, 0)


class DiagnosticTests(unittest.TestCase):
    def test_nested_policy_denial_is_distinct_and_sanitized(self):
        error = ExceptionGroup("sensitive " + SECRET, [RuntimeError("Network access to https://example.invalid/?token=" + SECRET + " was blocked by policy.")])
        result = failure_report(error, {"stage": "initialize"})
        self.assertEqual(result["failure_kind"], "network_policy_denied")
        self.assertNotIn(SECRET, json.dumps(result))
        self.assertNotIn("example.invalid", json.dumps(result))
    def test_permission_and_missing_dependency(self):
        for error, expected in [(PermissionError(SECRET), "local_permission_denied"),
                                (FileNotFoundError(SECRET), "local_dependency_missing")]:
            self.assertEqual(failure_report(error, {})["failure_kind"], expected)
    def test_stage_whitelist(self):
        self.assertNotIn(SECRET, json.dumps(failure_report(RuntimeError(SECRET), {"stage": SECRET})))
    def test_doctor_checks_without_state_contents_or_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)/"client"
            home = Path(temp)/"home"
            package = root/"node_modules/mcp-remote"
            (package/"dist").mkdir(parents=True)
            for path in [root/"launch.py", root/"oauth-client.json", package/"dist/proxy.js"]:
                path.write_text(SECRET)
            (package/"package.json").write_text('{"version":"0.15.2"}')
            node = root/"node"
            node.write_text("")
            node.chmod(0o700)
            state = home/".local/state/reminders-mcp-client"
            state.mkdir(parents=True, mode=0o700)
            cache = state/"tokens.json"
            cache.write_text(SECRET)
            before = cache.stat().st_mtime_ns
            result = offline_checks(root, home, node)
            self.assertEqual(result["status"], "LOCAL_CHECKS_PASS")
            self.assertEqual(result["network"], "NOT RUN")
            self.assertNotIn(SECRET, json.dumps(result))
            self.assertEqual(cache.stat().st_mtime_ns, before)
            (package/"package.json").write_text('{"version":"wrong"}')
            self.assertEqual(offline_checks(root, home, node)["status"], "LOCAL_CHECKS_BLOCKED")
            state.chmod(0o755)
            self.assertEqual(offline_checks(root, home, node)["status"], "LOCAL_CHECKS_BLOCKED")
            self.assertEqual(state.stat().st_mode & 0o777, 0o755)
    def test_missing_install_does_not_create_state(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)/"missing"
            result = offline_checks(root, root, root/"node")
            self.assertEqual(result["status"], "LOCAL_CHECKS_BLOCKED")
            self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
