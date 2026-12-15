import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

from server import Vaults, NoteError


class VaultTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.parent = self.home / "My Vaults"
        self.main = self.parent / "Main"
        self.other = self.parent / "Work"
        (self.other / ".obsidian").mkdir(parents=True)
        self.main.mkdir()
        self.vaults = Vaults(self.main, directory=self.parent)

    def test_single_vault_stays_scoped(self):
        single = Vaults(self.main)
        self.assertEqual(len(single.list_vaults()["vaults"]), 1)
        with self.assertRaises(NoteError):
            single.switch_vault(str(self.other))
        with self.assertRaises(NoteError):
            single.create_vault("New")

    def test_explicit_paths_and_duplicate_names(self):
        extra = self.home / "Work"
        extra.mkdir()
        vaults = Vaults(self.main, [extra], self.parent)
        with self.assertRaises(NoteError):
            vaults.switch_vault("Work")
        vaults.switch_vault(str(extra))
        self.assertEqual(vaults.select().root, extra)

    def test_boundaries(self):
        plain = self.parent / "Ordinary"
        plain.mkdir()
        for name in ("../Escape", "/tmp", "a/b", "a\\b", ".hidden", "", " main", "MAIN", "work"):
            with self.subTest(name=name), self.assertRaises(NoteError):
                self.vaults.create_vault(name)
        with self.assertRaises(FileExistsError):
            self.vaults.create_vault("Ordinary")
        self.assertFalse((plain / ".obsidian").exists())
        for path in (plain, self.home, self.other / ".obsidian"):
            with self.assertRaises(NoteError):
                self.vaults.switch_vault(str(path))

    def test_links_excluded(self):
        try:
            (self.parent / "Alias").symlink_to(self.other, target_is_directory=True)
        except OSError:
            self.skipTest("Cannot create symlinks")
        with self.assertRaises(NoteError):
            self.vaults.switch_vault("Alias")
        self.vaults.switch_vault("Work")
        self.other.rename(self.home / "Moved")
        self.other.symlink_to(self.home / "Moved", target_is_directory=True)
        with self.assertRaises(NoteError):
            self.vaults.select()

    def test_installed_server(self):
        installer = Path(__file__).resolve().parents[1] / "install.py"
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), CODEX_HOME=str(self.home))
        subprocess.run([sys.executable, str(installer), "--client", "codex",
                        "--vault", str(self.main), "--vaults-dir", str(self.parent)],
                       env=env, check=True, capture_output=True)
        config = tomllib.loads((self.home / "config.toml").read_text())
        server = config["mcp_servers"]["obsidian-notes"]
        calls = [
            ("create_vault", {"name": "Study"}),
            ("switch_vault", {"vault": "study"}),
            ("write_note", {"path": "Test.md", "content": "Study"}),
            ("write_note", {"path": "Test.md", "content": "Work", "vault": "Work"}),
            ("read_note", {"path": "Test.md"}),
            ("list_vaults", {}),
        ]
        lines = [json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call",
                             "params": {"name": name, "arguments": args}})
                 for i, (name, args) in enumerate(calls)]
        result = subprocess.run([server["command"], *server["args"]], check=True, text=True,
                                capture_output=True, input="\n".join(lines) + "\n")
        replies = [json.loads(json.loads(line)["result"]["content"][0]["text"])
                   for line in result.stdout.splitlines()]
        self.assertEqual(replies[0]["active"], str(self.main))
        self.assertEqual(replies[4]["content"], "Study")
        self.assertEqual(replies[5]["active"], str(self.parent / "Study"))
        self.assertEqual((self.other / "Test.md").read_text(), "Work")
        self.assertFalse((self.main / "Test.md").exists())
        self.assertEqual(self.vaults.select("Study").root, self.parent / "Study")
