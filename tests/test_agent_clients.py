import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest


INSTALLER = Path(__file__).resolve().parents[1] / "install.py"


class AgentClientsTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.vault = self.home / "Main Vault"
        self.vault.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        HERMES_HOME=str(self.home / "Hermes"), GROK_HOME=str(self.home / "Grok"),
                        KIMI_CODE_HOME=str(self.home / "Kimi"))

    def install(self, *names, vault=None, check=True):
        clients = [flag for name in names for flag in ("--client", name)]
        return subprocess.run([sys.executable, str(INSTALLER), "--vault", str(vault or self.vault),
                               "--vaults-dir", str(self.home), *clients], env=self.env, check=check,
                              text=True, capture_output=True)

    def verify_launch(self, command):
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "list_vaults"}}
        response = subprocess.check_output(command, input=json.dumps(request) + "\n", text=True)
        data = json.loads(json.loads(response)["result"]["content"][0]["text"])
        self.assertEqual(data["default"], str(self.vault))
        self.assertEqual(data["creation_directory"], str(self.home))

    def test_local_clients_and_aliases(self):
        self.install("hermes-agent", "kimi-code", "grok-cli")
        self.install("hermes", "kimicode", "grok-build")
        for folder, filename, parser, key in (
                ("Hermes", "config.yaml", json.loads, "mcp_servers"),
                ("Kimi", "mcp.json", json.loads, "mcpServers"),
                ("Grok", "config.toml", tomllib.loads, "mcp_servers")):
            root = self.home / folder
            entry = parser((root / filename).read_text(encoding="utf-8"))[key]["obsidian-notes"]
            self.verify_launch([entry["command"], *entry["args"]])
            self.assertEqual(len(list((root / "skills").glob("*/SKILL.md"))), 2)

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "PyYAML optional")
    def test_existing_hermes_yaml(self):
        import yaml
        path = self.home / "Hermes/config.yaml"
        path.parent.mkdir()
        for section in ("", "mcp_servers:\n", "mcp_servers: {}\n", "mcp_servers:\n  other: {command: keep}\n"):
            path.write_text("# keep\nmodel: abc\n" + section + "last: 123\n")
            self.install("hermes")
            self.install("hermes", vault=self.home)
            data = path.read_text()
            self.assertIn("# keep", data)
            config = yaml.safe_load(data)
            self.assertEqual(config["last"], 123)
            self.assertEqual(config["mcp_servers"]["obsidian-notes"]["args"][1], str(self.home))
            if "other" in section:
                self.assertEqual(config["mcp_servers"]["other"]["command"], "keep")

    def test_hermes_collision(self):
        path = self.home / "Hermes/config.yaml"
        path.parent.mkdir()
        original = b"mcp_servers:\n  obsidian-notes: {command: unrelated}\n"
        path.write_bytes(original)
        self.assertNotEqual(self.install("hermes", check=False).returncode, 0)
        self.assertEqual(path.read_bytes(), original)

    def test_bot_manual_setup(self):
        result = self.install("grok-bot")
        self.assertIn("cloud computer", result.stdout)
        self.verify_launch(shlex.split(result.stdout.split("Stdio command: ")[1].splitlines()[0]))
        self.assertFalse((self.home / "Grok").exists())
