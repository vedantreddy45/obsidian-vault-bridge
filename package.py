"""Build the downloadable Obsidian MCP ZIP, including Claude skill imports."""

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
NAME = "obsidian-notes-mcp"


def build():
    output = ROOT / "dist" / f"{NAME}.zip"
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name in ("README.md", "install.py", "server.py"):
            archive.write(ROOT / name, f"{NAME}/{name}")
        for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
            archive.write(skill, f"{NAME}/{skill.relative_to(ROOT).as_posix()}")
            skill_zip = BytesIO()
            with ZipFile(skill_zip, "w", compression=ZIP_DEFLATED) as import_archive:
                import_archive.write(skill, f"{skill.parent.name}/SKILL.md")
            archive.writestr(f"{NAME}/claude-skills/{skill.parent.name}.zip", skill_zip.getvalue())
    print(output)


if __name__ == "__main__":
    build()
