"""Connect local AI clients to a folder of Obsidian notes."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import stat
import sys
import tempfile
import tomllib


PACKAGE = Path(__file__).resolve().parent
NAME = "obsidian-notes"
LOCAL_CLIENTS = ("codex", "claude", "claude-code", "gemini", "copilot")
CLASSIC = "chatgpt-classic"
CLIENTS = (*LOCAL_CLIENTS, CLASSIC)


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


def update_codex_table(original, assignments, newline):
    """Replace only the launch fields in a standalone Codex server table."""
    lines = original.splitlines(keepends=True)
    header = re.compile(r'''\s*\[\s*mcp_servers\s*\.\s*(?:obsidian-notes|"obsidian-notes"|'obsidian-notes')\s*\]\s*(?:#.*)?''')
    start = next((index + 1 for index, line in enumerate(lines) if header.fullmatch(line.rstrip())), None)
    if start is None:
        return original
    end = next((index for index in range(start, len(lines)) if lines[index].lstrip().startswith("[")), len(lines))
    for key, assignment in assignments.items():
        for index in range(start, end):
            if not re.match(rf"\s*{key}\s*=", lines[index]):
                continue
            for stop in range(index + 1, end + 1):
                try:
                    tomllib.loads("".join(lines[index:stop]))
                except tomllib.TOMLDecodeError:
                    continue
                lines[index:stop] = [assignment + newline]
                end -= stop - index - 1
                break
            break
    return "".join(lines)


def install_codex(home, entry):
    config = (path_setting("CODEX_HOME", home / ".codex") / "config.toml").resolve()
    try:
        original = config.read_bytes().decode("utf-8")
    except FileNotFoundError:
        original = ""
    settings = tomllib.loads(original)
    servers = settings.setdefault("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ValueError(f"{config} must use a TOML table for mcp_servers.")
    previous = servers.get(NAME)
    assignments = {key: f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in entry.items()}
    newline = "\r\n" if "\r\n" in original else "\n"
    if previous is None:
        block = newline.join((f"[mcp_servers.{NAME}]", *assignments.values())) + newline
        separator = ""
        if original:
            separator = newline if original.endswith(newline) else newline * 2
        updated = original + separator + block
        servers[NAME] = entry
    else:
        old_args = previous.get("args") if isinstance(previous, dict) else None
        if not isinstance(old_args, list) or old_args[:1] != entry["args"][:1]:
            raise ValueError(f"{config} already has a different {NAME} server. Update it in desktop Settings > MCP servers.")
        if all(previous.get(key) == value for key, value in entry.items()):
            print(f"  Server already configured in {config}")
            return
        updated = update_codex_table(original, assignments, newline)
        servers[NAME] = {**previous, **entry}

    # Verify the candidate changes only the intended server before saving it.
    try:
        matches = tomllib.loads(updated) == settings
    except tomllib.TOMLDecodeError:
        matches = False
    if not matches:
        raise ValueError(f"Could not safely update {config}. Add {NAME} in desktop Settings > MCP servers using STDIO.\n"
                         + "\n".join(assignments.values()))
    atomic_write(config, updated.encode("utf-8"))
    print(f"  Configured {config}")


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


def show_classic_setup(vault):
    command = shlex.join((sys.executable, str(PACKAGE / "server.py"), str(vault)))
    print("\nChatGPT Classic (regular Chat)")
    print("  This path uses a private custom plugin and an OpenAI Secure MCP Tunnel.")
    print("  Set up the tunnel and runtime key: https://developers.openai.com/api/docs/guides/secure-mcp-tunnels")
    print("  When initializing tunnel-client, pass this entire value to --mcp-command:")
    print(f"    {command}")
    print("  With the tunnel running, open ChatGPT on the web and go to Plugins → Add custom MCP server.")
    print("  Choose Tunnel, select your tunnel, and install the resulting private plugin.")
    print("  Classic setup is pending until you connect the tunnel and install the plugin.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    vault_options = parser.add_mutually_exclusive_group()
    vault_options.add_argument("--vault", type=Path, help="Existing vault or a folder inside it.")
    vault_options.add_argument("--new-vault", type=Path, help="Create a new vault folder here.")
    parser.add_argument("--client", action="append", choices=(*CLIENTS, "all"),
                        help="Repeat to select multiple clients. 'all' configures local clients only. "
                             "'chatgpt-classic' prints the separate private plugin setup.")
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
            print("Codex desktop, CLI, and IDE (local): codex")
            print("ChatGPT Classic (private plugin): chatgpt-classic")
            print("Other local clients: claude, claude-code, gemini, copilot")
            prompt = "Clients, separated by spaces [all local clients]: "
            selected = input(prompt).lower().split() or ["all"]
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
    local_selected = [client for client in LOCAL_CLIENTS if client in selected or "all" in selected]
    for client in local_selected:
        print(f"Setting up {client}", flush=True)
        try:
            install_client(client, vault)
        except (OSError, ValueError) as error:
            print(f"  {error}", file=sys.stderr)
            failed = True
    if local_selected:
        print("Restart the configured clients or start a new local session to load the server and skills.")
    if CLASSIC in selected:
        show_classic_setup(vault)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
