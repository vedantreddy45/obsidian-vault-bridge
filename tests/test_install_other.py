import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest


INSTALLER = Path(__file__).resolve().parents[1] / "install.py"


class OtherInstallTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.env = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home),
                    "PATH": str(self.home / "empty-path"), "GROK_HOME": str(self.home / "grok-home"),
                    "CODEX_HOME": str(self.home / ".codex"),
                    "XDG_CONFIG_HOME": str(self.home / ".config"), "APPDATA": str(self.home / "AppData")}
        self.vault = self.home / "Existing Vault"
        self.vault.mkdir()

    def install(self, *options, input=None):
        return subprocess.run([sys.executable, str(INSTALLER), "--vault", str(self.vault), *options],
                              input=input, env=self.env, capture_output=True, text=True)

    def test_interactive_grok_cli(self):
        root = self.home / "grok-home"
        root.mkdir()
        config = root / "config.toml"
        config.write_text('# My settings\n[mcp_servers.other]\nurl = "https://example.com"\n', encoding="utf-8")
        result = self.install(input="other\ngrok cli\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        settings = tomllib.loads(config.read_text(encoding="utf-8"))["mcp_servers"]
        self.assertEqual(settings["other"]["url"], "https://example.com")
        self.assertEqual(settings["obsidian-notes"]["args"], [str(INSTALLER.with_name("server.py")), str(self.vault)])
        self.assertEqual(len(list((root / "skills").glob("*/SKILL.md"))), 2)

    def test_discovers_existing_json_mcp_config(self):
        path = self.home / ".config" / "example-cli" / "mcp.json"
        path.parent.mkdir(parents=True)
        path.write_text('{"mcpServers": {"other": {"url": "https://example.com"}}}', encoding="utf-8")
        result = self.install("--client", "other", "--other-app", "example-cli")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        entries = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(entries["other"]["url"], "https://example.com")
        self.assertEqual(entries["obsidian-notes"]["args"][-1], str(self.vault))

    def test_other_routes_known_app_to_its_installer(self):
        result = self.install(input="other\nCodex CLI\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        path = self.home / ".codex" / "config.toml"
        entries = tomllib.loads(path.read_text(encoding="utf-8"))["mcp_servers"]
        self.assertEqual(entries["obsidian-notes"]["args"][-1], str(self.vault))

    def test_discovers_jsonc_and_preserves_comment(self):
        path = self.home / ".config" / "example" / "mcp.jsonc"
        path.parent.mkdir(parents=True)
        path.write_text('{"servers": {\n  // Keep this comment.\n  "other": {"type": "http"},\n}}', encoding="utf-8")
        result = self.install("--client", "other", "--other-app", "example")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        contents = path.read_text(encoding="utf-8")
        self.assertIn('"obsidian-notes":', contents)
        self.assertIn('"type": "stdio"', contents)
        self.assertIn("// Keep this comment.", contents)
        self.assertEqual(self.install("--client", "other", "--other-app", "example").returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), contents)

    def test_other_prompts_for_an_existing_custom_path(self):
        path = self.home / "custom.json"
        path.write_text('{"mcpServers": {}}', encoding="utf-8")
        result = self.install(input=f"other\nexample\n{path}\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("MCP config path:", result.stdout)
        entries = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(entries["obsidian-notes"]["args"][-1], str(self.vault))

    def test_unrecognized_config_is_preserved(self):
        path = self.home / "example.json"
        original = b'{"enabled": true}'
        path.write_bytes(original)
        result = self.install("--client", "other", "--other-config", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(path.read_bytes(), original)
