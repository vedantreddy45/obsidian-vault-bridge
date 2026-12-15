import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


INSTALLER = Path(__file__).resolve().parents[1] / "install.py"


class OpenCodeInstallTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.env = {**os.environ, "PATH": str(self.home / "empty-path"),
                    "HOME": str(self.home), "USERPROFILE": str(self.home),
                    "XDG_CONFIG_HOME": str(self.home / "config")}
        self.env.pop("OPENCODE_CONFIG", None)
        self.root = self.home / "config" / "opencode"
        self.vault = self.home / "My notes café"
        self.vault.mkdir()

    def install(self, vault=None):
        return subprocess.run([sys.executable, str(INSTALLER), "--client", "opencode",
                               "--vault", str(vault or self.vault)],
                              env=self.env, capture_output=True, text=True)

    def test_setup_without_cli_and_mcp_discovery(self):
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((self.root / "opencode.json").read_text(encoding="utf-8"))
        server = config["mcp"]["obsidian-notes"]
        self.assertEqual(server["type"], "local")
        self.assertEqual(Path(server["command"][-1]), self.vault)
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        process = subprocess.run(server["command"], input=json.dumps(request) + "\n",
                                 capture_output=True, text=True, check=True)
        tools = json.loads(process.stdout)["result"]["tools"]
        self.assertEqual({tool["name"] for tool in tools},
                         {"create_folder", "list_folder", "read_note", "write_note",
                          "list_vaults", "switch_vault", "create_vault"})
        self.assertEqual(len(list((self.root / "skills").glob("*/SKILL.md"))), 2)

    def test_v2_jsonc_preserves_other_servers_and_comments(self):
        self.root.mkdir(parents=True)
        config = self.root / "opencode.jsonc"
        existing = b'''{
  // Preserve this config comment.
  "mcp": {
    "servers": {
      "example": {"type": "remote", "url": "https://example.com/mcp"}, // Keep this.
    },
  },
}
'''
        config.write_bytes(existing)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        first = config.read_bytes()
        self.assertIn(b'"servers": {\n      "obsidian-notes":', first)
        self.assertIn(b'"https://example.com/mcp"}, // Keep this.', first)
        self.assertIn(b'// Preserve this config comment.', first)
        self.assertEqual(self.install().returncode, 0)
        self.assertEqual(config.read_bytes(), first)
        new_vault = self.home / "Other Vault"
        new_vault.mkdir()
        self.assertEqual(self.install(new_vault).returncode, 0)
        self.assertIn(b'Other Vault', config.read_bytes())
        self.assertIn(b'"https://example.com/mcp"}, // Keep this.', config.read_bytes())

    def test_custom_config_collision_is_preserved(self):
        config = self.home / "custom.json"
        self.env["OPENCODE_CONFIG"] = str(config)
        original = b'{"mcp":{"obsidian-notes":{"type":"remote","url":"https://example.com"}}}'
        config.write_bytes(original)
        result = self.install()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(config.read_bytes(), original)
