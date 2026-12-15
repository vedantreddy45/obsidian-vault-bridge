"""Build the Obsidian Vault Bridge ZIP, including Claude skill imports."""

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parent
NAME = "obsidian-vault-bridge"


def add(archive, name, data):
    # Keep local timestamps and platform-specific permissions out of release archives.
    info = ZipInfo(name)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data, compress_type=ZIP_DEFLATED)


def build():
    output = ROOT / "dist" / f"{NAME}.zip"
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name in ("LICENSE", "README.md", "install.py", "server.py"):
            add(archive, f"{NAME}/{name}", (ROOT / name).read_bytes())
        for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
            add(archive, f"{NAME}/{skill.relative_to(ROOT).as_posix()}", skill.read_bytes())
            skill_zip = BytesIO()
            with ZipFile(skill_zip, "w", compression=ZIP_DEFLATED) as import_archive:
                add(import_archive, f"{skill.parent.name}/SKILL.md", skill.read_bytes())
                add(import_archive, f"{skill.parent.name}/LICENSE", (ROOT / "LICENSE").read_bytes())
            add(archive, f"{NAME}/claude-skills/{skill.parent.name}.zip", skill_zip.getvalue())
    print(output)


if __name__ == "__main__":
    build()
