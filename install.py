"""Connect local AI clients to a folder of Obsidian notes."""

import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib


PACKAGE = Path(__file__).resolve().parent
NAME = "obsidian-notes"
CLIENTS = ("codex", "claude", "claude-code", "gemini", "copilot")


def path_setting(variable, fallback):
    return Path(os.environ.get(variable) or fallback).expanduser()


def claude_desktop_config(home):
    if sys.platform == "darwin":
        config = home / "Library" / "Application Support"
    elif os.name == "nt":
        config = path_setting("APPDATA", home / "AppData" / "Roaming")
    else:
        config = path_setting("XDG_CONFIG_HOME", home / ".config")
    return config / "Claude" / "claude_desktop_config.json"


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as staged:
        temporary = Path(staged.name)
    try:
        temporary.write_bytes(data)
        if path.exists():
            temporary.chmod(stat.S_IMODE(path.stat().st_mode))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def install_json(path, entry):
    path = path.resolve()
    try:
        original = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        settings = {}
    else:
        try:
            settings = json.loads(original)
        except ValueError:
            raise ValueError(f"{path} is not valid JSON. Add this entry under mcpServers:\n"
                             f"{json.dumps({NAME: entry}, indent=2)}") from None
    if not isinstance(settings, dict) or not isinstance(settings.setdefault("mcpServers", {}), dict):
        raise ValueError(f"{path} must contain a JSON object with an mcpServers object.")
    servers = settings["mcpServers"]
    previous = servers.get(NAME)
    if previous == entry:
        print(f"  Server already configured in {path}")
        return
    if NAME in servers:
        old_args = previous.get("args") if isinstance(previous, dict) else None
        if not isinstance(old_args, list) or old_args[:1] != entry["args"][:1]:
            raise ValueError(f"{path} already has a different {NAME} server. Rename or remove that entry first.")
        entry = {**previous, **entry}
    servers[NAME] = entry
    data = (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    atomic_write(path, data)
    print(f"  Configured {path}")


def install_skills(root):
    for source in sorted((PACKAGE / "skills").glob("*/SKILL.md")):
        target = root / source.parent.name / source.name
        data = source.read_bytes()
        if target.exists():
            if target.read_bytes() != data:
                raise ValueError(f"{target} contains a different skill. Move or rename it before installing.")
            continue
        atomic_write(target, data)
        print(f"  Installed {target}")


def install_codex(home, entry):
    executable = shutil.which("codex")
    if not executable:
        raise ValueError("The Codex CLI was not found on PATH. Add this block to your Codex config.toml:\n"
                         f"[mcp_servers.{NAME}]\ncommand = {json.dumps(entry['command'], ensure_ascii=False)}\n"
                         f"args = {json.dumps(entry['args'], ensure_ascii=False)}")
    config = path_setting("CODEX_HOME", home / ".codex") / "config.toml"
    # Use Codex to write TOML so unrelated settings are preserved.
    if config.is_file():
        with config.open("rb") as settings:
            previous = tomllib.load(settings).get("mcp_servers", {}).get(NAME)
        if previous is not None and previous.get("args", [])[:1] != entry["args"][:1]:
            raise ValueError(f"{config} already has a different {NAME} server. Rename or remove that entry first.")
        if previous and all(previous.get(key) == entry[key] for key in ("command", "args")):
            print(f"  Server already configured in {config}")
            return
    config.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([executable, "mcp", "add", NAME, "--", entry["command"], *entry["args"]], check=True)


def install_client(client, vault):
    home = Path.home()
    entry = {"command": sys.executable, "args": [str(PACKAGE / "server.py"), str(vault)]}
    if client == "codex":
        install_skills(home / ".agents" / "skills")
        install_codex(home, entry)
    elif client == "claude":
        install_json(claude_desktop_config(home), entry)
        print("  Optional: Import the two ZIPs from claude-skills under Customize > Skills in Claude.")
    elif client == "claude-code":
        root = path_setting("CLAUDE_CONFIG_DIR", home / ".claude")
        config = root / ".claude.json" if os.environ.get("CLAUDE_CONFIG_DIR") else home / ".claude.json"
        install_json(config, {**entry, "type": "stdio"})
        install_skills(root / "skills")
    elif client == "gemini":
        root = path_setting("GEMINI_CLI_HOME", home) / ".gemini"
        install_json(root / "settings.json", entry)
        install_skills(root / "skills")
    elif client == "copilot":
        root = path_setting("COPILOT_HOME", home / ".copilot")
        install_json(root / "mcp-config.json", {**entry, "type": "stdio", "tools": ["*"]})
        install_skills(root / "skills")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    vault_options = parser.add_mutually_exclusive_group()
    vault_options.add_argument("--vault", type=Path, help="Existing vault or a folder inside it.")
    vault_options.add_argument("--new-vault", type=Path, help="Create a new vault folder here.")
    parser.add_argument("--client", action="append", choices=(*CLIENTS, "all"),
                        help="Client to configure. Repeat for multiple clients or use all.")
    args = parser.parse_args()

    try:
        create = args.new_vault is not None
        vault = args.new_vault or args.vault
        if vault is None:
            mode = input("Use an [e]xisting vault or create a [n]ew vault? [e] ").strip().lower() or "e"
            if mode not in {"e", "n"}:
                raise ValueError("Enter e for an existing vault or n for a new vault.")
            create = mode == "n"
            location = input("Folder path: ").strip()
            if not location:
                raise ValueError("Enter a vault folder path.")
            vault = Path(location)
        selected = args.client
        if selected is None:
            print(f"Clients: {', '.join(CLIENTS)}")
            selected = input("Clients to configure, separated by spaces [all]: ").lower().split() or ["all"]
        if not set(selected) <= {*CLIENTS, "all"}:
            raise ValueError(f"Choose from {', '.join(CLIENTS)}, or all.")
        vault = vault.expanduser().resolve()
        if create:
            vault.mkdir(parents=True, exist_ok=False)
            print(f"Created {vault}. In Obsidian, use Open folder as vault and select it.")
        elif not vault.is_dir():
            raise ValueError(f"Vault directory does not exist: {vault}")
    except (OSError, ValueError, EOFError) as error:
        parser.exit(1, f"Setup: {error or 'Supply a vault and clients, or run setup interactively.'}\n")

    failed = False
    for client in CLIENTS:
        if client not in selected and "all" not in selected:
            continue
        print(f"Setting up {client}", flush=True)
        try:
            install_client(client, vault)
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(f"  {error}", file=sys.stderr)
            failed = True
    print("Restart the configured clients or start a new local session to load the server and skills.")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
