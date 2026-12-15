import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest


SOURCE = Path(__file__).resolve().parents[1]


class MovePackageTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        home = root / "home"
        home.mkdir()
        self.vault = root / "Existing Vault"
        self.vault.mkdir()
        self.old = self.copy_package(root / "Original Package")
        self.new = self.copy_package(root / "New Package café")
        self.env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home),
                    "PATH": str(root / "empty-path"), "CODEX_HOME": str(home / ".codex"),
                    "CLAUDE_CONFIG_DIR": str(home / ".claude"), "GEMINI_CLI_HOME": str(home),
                    "COPILOT_HOME": str(home / ".copilot"), "XDG_CONFIG_HOME": str(home / ".config"),
                    "APPDATA": str(home / "AppData" / "Roaming")}
        for key in ("OPENCODE_CONFIG", "KIMI_CODE_HOME", "GROK_HOME", "HERMES_HOME"):
            self.env.pop(key, None)
        desktop_root = home / ".config"
        if sys.platform == "darwin":
            desktop_root = home / "Library" / "Application Support"
        elif os.name == "nt":
            desktop_root = Path(self.env["APPDATA"])
        self.codex_config = home / ".codex" / "config.toml"
        self.json_configs = (
            desktop_root / "Claude" / "claude_desktop_config.json",
            home / ".claude" / ".claude.json",
            home / ".gemini" / "settings.json",
            home / ".copilot" / "mcp-config.json",
        )
        self.opencode_config = home / ".config" / "opencode" / "opencode.jsonc"
        self.opencode_config.parent.mkdir(parents=True)
        self.opencode_config.write_text('{"mcp":{"servers":{}}}', encoding="utf-8")

    @staticmethod
    def copy_package(destination):
        shutil.copytree(SOURCE / "skills", destination / "skills")
        for name in ("install.py", "server.py"):
            shutil.copyfile(SOURCE / name, destination / name)
        return destination

    def install(self, package, client="all"):
        result = subprocess.run([sys.executable, str(package / "install.py"), "--client", client,
                                 "--vault", str(self.vault)], env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_registered(self, package):
        args = [str(package / "server.py"), str(self.vault)]
        settings = tomllib.loads(self.codex_config.read_text(encoding="utf-8"))
        self.assertEqual(settings["mcp_servers"]["obsidian-notes"]["args"], args)
        for path in self.json_configs:
            settings = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(settings["mcpServers"]["obsidian-notes"]["args"], args, str(path))
        settings = json.loads(self.opencode_config.read_text(encoding="utf-8"))
        self.assertEqual(settings["mcp"]["servers"]["obsidian-notes"]["command"][1:], args)

    def test_reinstall_all_apps_with_original_package_present(self):
        self.install(self.old)
        self.assert_registered(self.old)
        self.install(self.new)
        self.assert_registered(self.new)

    def test_reinstall_all_apps_after_original_package_is_deleted(self):
        self.install(self.old)
        copilot = self.json_configs[-1]
        settings = json.loads(copilot.read_text(encoding="utf-8"))
        settings["mcpServers"]["obsidian-notes"]["tools"] = ["read_note"]
        settings["mcpServers"]["other"] = {"type": "remote", "url": "https://example.com"}
        copilot.write_text(json.dumps(settings), encoding="utf-8")
        shutil.rmtree(self.old)
        self.install(self.new)
        self.assert_registered(self.new)
        updated = json.loads(copilot.read_text(encoding="utf-8"))
        self.assertEqual(updated["mcpServers"]["obsidian-notes"]["tools"], ["read_note"])
        self.assertEqual(updated["mcpServers"]["other"], settings["mcpServers"]["other"])
