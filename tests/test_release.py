from io import BytesIO
from pathlib import Path
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
NAME = "obsidian-vault-bridge"


class ReleaseTest(unittest.TestCase):
    def test_distributed_files_match_sources(self):
        with ZipFile(ROOT / "dist" / f"{NAME}.zip") as archive:
            self.assertIsNone(archive.testzip())
            for filename in ("LICENSE", "README.md", "install.py", "server.py"):
                self.assertEqual(archive.read(f"{NAME}/{filename}"), (ROOT / filename).read_bytes())
            for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
                path = f"{skill.parent.name}/SKILL.md"
                self.assertEqual(archive.read(f"{NAME}/skills/{path}"), skill.read_bytes())
                data = archive.read(f"{NAME}/claude-skills/{skill.parent.name}.zip")
                with ZipFile(BytesIO(data)) as standalone:
                    self.assertEqual(standalone.read(path), skill.read_bytes())
                    self.assertEqual(standalone.read(f"{skill.parent.name}/LICENSE"),
                                     (ROOT / "LICENSE").read_bytes())
