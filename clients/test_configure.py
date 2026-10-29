import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import configure


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.patch = patch.object(configure, "HOME", self.home)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_jsonc_preserves_comments_and_other_servers(self):
        (self.home / "config.jsonc").write_text('// keep this\n{"mcp":{"other":{"key":"synthetic-secret"}}}\n')
        _, _, _, result, _ = configure.prepare("test", "config.jsonc", "json", ["mcp"], configure.ENTRY)
        text = result.decode()
        self.assertIn("// keep this", text)
        parsed = configure.jsonc(text)["value"]
        self.assertEqual(parsed["mcp"]["other"], {"key": "synthetic-secret"})

    def test_toml_add_is_idempotent(self):
        p = self.home / "config.toml"
        p.write_text('# preserve\n[other]\nx = "unchanged"\n')
        _, _, _, result, _ = configure.prepare("test", "config.toml", "toml", ["mcp_servers"], configure.ENTRY)
        p.write_bytes(result)
        _, _, before, after, _ = configure.prepare("test", "config.toml", "toml", ["mcp_servers"], configure.ENTRY)
        self.assertEqual(before, after)
        self.assertIn(b"# preserve", after)

    def test_conflicting_entry_refused(self):
        p = self.home / "config.json"
        p.write_text(json.dumps({"mcpServers": {configure.NAME: {"command": "different"}}}))
        before = p.read_bytes()
        with self.assertRaises(RuntimeError):
            configure.prepare("test", "config.json", "json", ["mcpServers"], configure.ENTRY)
        self.assertEqual(p.read_bytes(), before)

    def test_symlink_not_replaced(self):
        (self.home / "real.json").write_text('{}')
        (self.home / "config.json").symlink_to(self.home / "real.json")
        with self.assertRaises(RuntimeError):
            configure.prepare("test", "config.json", "json", ["mcpServers"], configure.ENTRY)

    def test_yaml_preserves_other_sections(self):
        import yaml
        p = self.home / "config.yaml"
        p.write_text('# keep\nmcp_servers:\n  other:\n    command: old\nmodel:\n  default: same\n')
        with patch.object(configure, "yaml_parse", yaml.safe_load):
            _, _, _, result, _ = configure.prepare("test", "config.yaml", "yaml", ["mcp_servers"], configure.ENTRY)
        self.assertIn(b"# keep", result)
        self.assertEqual(yaml.safe_load(result)["model"], {"default": "same"})


if __name__ == "__main__":
    unittest.main()
