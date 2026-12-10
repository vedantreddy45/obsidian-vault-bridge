import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest


INSTALLER = Path(__file__).resolve().parents[1] / "install.py"


class DesktopInstallTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env = {**os.environ, "PATH": str(self.root / "empty-path"),
                    "HOME": str(self.root), "USERPROFILE": str(self.root),
                    "CODEX_HOME": str(self.root / "custom-codex")}
        self.config = self.root / "custom-codex" / "config.toml"
        self.vault = self.root / "Notes café"
        self.vault.mkdir()

    def install(self, vault=None):
        return subprocess.run([sys.executable, str(INSTALLER), "--client", "codex",
                               "--vault", str(vault or self.vault)],
                              env=self.env, capture_output=True, text=True)

    def test_interactive_setup_lists_one_codex_option(self):
        result = subprocess.run([sys.executable, str(INSTALLER), "--vault", str(self.vault)],
                                env=self.env, input="codex\n", capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Setting up codex"), 1)
        self.assertIn("ChatGPT desktop in Codex mode, Codex desktop, CLI, and IDE", result.stdout)
        self.assertNotIn("chatgpt-classic", result.stdout)
        self.assertNotIn("chatgpt-desktop", result.stdout)
        self.assertIn("switch to Codex", result.stdout)
        settings = tomllib.loads(self.config.read_text(encoding="utf-8"))
        self.assertEqual(list(settings["mcp_servers"]), ["obsidian-notes"])

    def test_fresh_install_without_cli(self):
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        entry = tomllib.loads(self.config.read_text(encoding="utf-8"))["mcp_servers"]["obsidian-notes"]
        self.assertEqual(entry["args"], [str(INSTALLER.with_name("server.py")), str(self.vault.resolve())])
        self.assertEqual(len(list((self.root / ".agents" / "skills").glob("*/SKILL.md"))), 2)
        original = self.config.read_bytes()
        self.assertEqual(self.install().returncode, 0)
        self.assertEqual(self.config.read_bytes(), original)

    def test_reinstall_preserves_unrelated_toml(self):
        self.config.parent.mkdir()
        original = b'# keep this comment\r\nmodel = "example"\r\n[mcp_servers.other]\r\ncommand = "other"\r\n'
        self.config.write_bytes(original)
        self.assertEqual(self.install().returncode, 0)
        self.assertTrue(self.config.read_bytes().startswith(original))
        second_vault = self.root / "Second Vault"
        second_vault.mkdir()
        result = self.install(second_vault)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.config.read_bytes().startswith(original))
        settings = tomllib.loads(self.config.read_text(encoding="utf-8"))
        self.assertEqual(settings["mcp_servers"]["obsidian-notes"]["args"][1], str(second_vault.resolve()))

    def test_conflicting_entry_stays_unchanged(self):
        self.config.parent.mkdir()
        original = b'[mcp_servers.obsidian-notes]\ncommand = "other"\nargs = ["other.py"]\n'
        self.config.write_bytes(original)
        self.assertNotEqual(self.install().returncode, 0)
        self.assertEqual(self.config.read_bytes(), original)
