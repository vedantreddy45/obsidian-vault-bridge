"""Set up Obsidian Vault Bridge with a local client."""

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
CLIENTS = {
    "chatgpt-desktop": "codex",
    "codex-desktop": "codex",
    "codex-cli": "codex",
    "codex-ide-extension": "codex",
    "claude-desktop": "claude",
    "claude-cli": "claude-code",
    "gemini-cli": "gemini",
    "hermes-agent": "hermes",
    "kimi-code": "kimi",
    "grok-cli": "grok",
    "copilot-cli": "copilot",
    "copilot-vscode": "copilot",
    "opencode-desktop": "opencode",
    "opencode-cli": "opencode",
}
ALIASES = {"kimicode": "kimi", "kimi-code-cli": "kimi", "grok-build": "grok",
           "grok-build-cli": "grok", "grok-bot": "grok-bot", "grokbot": "grok-bot"}
CLIENT_CHOICES = tuple(dict.fromkeys((*CLIENTS, *CLIENTS.values(), *ALIASES, "other", "all")))


def client_name(name):
    return CLIENTS.get(name, ALIASES.get(name, name))

JSONC_COMMENTS = re.compile(r'"(?:[^"\\]|\\.)*"|//[^\r\n]*|/\*.*?\*/', re.DOTALL)
JSONC_COMMAS = re.compile(r'"(?:[^"\\]|\\.)*"|,(?=\s*[}\]])')
PYTHON_COMMAND = re.compile(r"python(?:\d+(?:\.\d+)*)?w?(?:\.exe)?", re.IGNORECASE)
SERVER_IDENTITY = re.compile(rb'"serverInfo"\s*:\s*\{\s*"name"\s*:\s*"obsidian-notes"')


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


def is_package_launch(command, args, entry):
    if not isinstance(args, list) or not args or not all(isinstance(arg, str) for arg in args):
        return False
    script = Path(args[0])
    if script == Path(entry["args"][0]):
        return True
    # Earlier installers saved an absolute Python command, script path, and vault path.
    if (len(args) < 2 or len(args) % 2
            or any(flag not in {"--extra-vault", "--vaults-dir"} or not Path(path).is_absolute()
                   for flag, path in zip(args[2::2], args[3::2]))
            or not script.is_absolute() or script.name != "server.py"
            or not Path(args[1]).is_absolute() or not isinstance(command, str)
            or not Path(command).is_absolute()):
        return False
    if command != entry["command"] and not PYTHON_COMMAND.fullmatch(Path(command).name):
        return False
    try:
        info = script.stat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    if not stat.S_ISREG(info.st_mode):
        return False
    try:
        with script.open("rb") as server:
            return bool(SERVER_IDENTITY.search(server.read(64 * 1024)))
    except OSError:
        return False


def install_json(path, entry, *, server_key="mcpServers"):
    path = path.resolve()
    try:
        original = path.read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        original = "{}\n"
    jsonc = path.suffix == ".jsonc"
    source = plain_json(original) if jsonc else original
    try:
        settings = json.loads(source)
    except ValueError:
        raise ValueError(f"{path} is not valid {'JSONC' if jsonc else 'JSON'}. Add this entry under {server_key}:\n"
                         f"{json.dumps({NAME: entry}, indent=2)}") from None
    if not isinstance(settings, dict) or not isinstance(settings.get(server_key, {}), dict):
        raise ValueError(f"{path} must contain a JSON object with a {server_key} object.")
    has_servers = server_key in settings
    servers = settings.setdefault(server_key, {})
    previous = servers.get(NAME)
    if NAME in servers:
        if not isinstance(previous, dict) or not is_package_launch(previous.get("command"), previous.get("args"), entry):
            raise ValueError(f"{path} already has a different {NAME} server. Rename or remove that entry first.")
        entry = {**entry, **previous, "command": entry["command"], "args": entry["args"]}
        if previous == entry:
            print(f"  Server already configured in {path}")
            return
    if jsonc:
        root = skip_json_space(source, 0)
        if not has_servers:
            updated = add_json_member(original, root, 0, server_key, {NAME: entry}, has_members=len(settings) > 1)
        else:
            start, _ = dict(json_members(source, root))[server_key]
            if previous is None:
                updated = add_json_member(original, start, 1, NAME, entry, has_members=bool(servers))
            else:
                first, last = dict(json_members(source, start))[NAME]
                updated = original[:first] + json.dumps(entry, ensure_ascii=False) + original[last:]
        servers[NAME] = entry
        if json.loads(plain_json(updated)) != settings:
            raise ValueError(f"Could not safely add {NAME} to {path}.")
    else:
        servers[NAME] = entry
        updated = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
    atomic_write(path, updated.encode("utf-8"))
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


def update_toml_table(original, assignments, newline):
    """Replace only the launch fields in a standalone server table."""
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


def install_toml(config, entry):
    config = config.resolve()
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
        if not isinstance(previous, dict) or not is_package_launch(previous.get("command"), previous.get("args"), entry):
            raise ValueError(f"{config} already has a different {NAME} server. Rename or remove that entry first.")
        if all(previous.get(key) == value for key, value in entry.items()):
            print(f"  Server already configured in {config}")
            return
        updated = update_toml_table(original, assignments, newline)
        servers[NAME] = {**previous, **entry}

    # Verify the candidate changes only the intended server before saving it.
    try:
        matches = tomllib.loads(updated) == settings
    except tomllib.TOMLDecodeError:
        matches = False
    if not matches:
        raise ValueError(f"Could not safely update {config}. Add {NAME} in your app's MCP settings using STDIO.\n"
                         + "\n".join(assignments.values()))
    atomic_write(config, updated.encode("utf-8"))
    print(f"  Configured {config}")


def plain_json(source):
    # Keep character offsets aligned with the original file for a targeted edit.
    def mask(match):
        token = match[0]
        return token if token.startswith('"') else re.sub(r"[^\r\n]", " ", token)

    return JSONC_COMMAS.sub(mask, JSONC_COMMENTS.sub(mask, source))


def json_members(source, start):
    decoder = json.JSONDecoder()
    cursor = start + 1
    while (cursor := skip_json_space(source, cursor)) < len(source) and source[cursor] != "}":
        key, cursor = decoder.raw_decode(source, cursor)
        value_start = skip_json_space(source, skip_json_space(source, cursor) + 1)
        _, cursor = decoder.raw_decode(source, value_start)
        yield key, (value_start, cursor)
        cursor = skip_json_space(source, cursor)
        if source[cursor] != ",":
            break
        cursor += 1


def skip_json_space(source, start):
    while start < len(source) and source[start] in " \t\r\n":
        start += 1
    return start


def add_json_member(original, start, depth, key, value, *, has_members):
    newline = "\r\n" if "\r\n" in original else "\n"
    label = f"{json.dumps(key)}: {json.dumps(value, indent=2, ensure_ascii=False)}"
    indent = "  " * (depth + 1)
    member = newline.join(indent + line for line in label.split("\n"))
    suffix = "," if has_members else ""
    remainder = original[start + 1:]
    if not remainder.startswith(("\r", "\n")):
        suffix += newline + "  " * depth
    return original[:start + 1] + newline + member + suffix + remainder


def install_opencode(home, entry):
    root = path_setting("XDG_CONFIG_HOME", home / ".config") / "opencode"
    commented = root / "opencode.jsonc"
    config = path_setting("OPENCODE_CONFIG", commented if commented.is_file() else root / "opencode.json").resolve()
    try:
        original = config.read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        original = "{}\n"
    source = plain_json(original)
    try:
        settings = json.loads(source)
    except ValueError as error:
        raise ValueError(f"Could not read {config} as JSON or JSONC: {error}") from None
    if not isinstance(settings, dict) or not isinstance(settings.get("mcp", {}), dict):
        raise ValueError(f"{config} must contain an object with an optional mcp object.")

    server = {"type": "local", "command": [entry["command"], *entry["args"]]}
    root_start = skip_json_space(source, 0)
    if "mcp" not in settings:
        updated = add_json_member(original, root_start, 0, "mcp", {NAME: server}, has_members=bool(settings))
        settings["mcp"] = {NAME: server}
    else:
        mcp = settings["mcp"]
        mcp_start, _ = dict(json_members(source, root_start))["mcp"]
        servers, start, depth = mcp, mcp_start, 1
        # V2 reads V1 entries too. Match the user's existing V2 server table when present.
        if "servers" in mcp:
            servers = mcp["servers"]
            if not isinstance(servers, dict) or NAME in mcp:
                raise ValueError(f"Check mcp and mcp.servers in {config} before installing {NAME}.")
            start, _ = dict(json_members(source, mcp_start))["servers"]
            depth = 2
        previous = servers.get(NAME)
        if NAME not in servers:
            updated = add_json_member(original, start, depth, NAME, server, has_members=bool(servers))
            servers[NAME] = server
        else:
            old_command = previous.get("command") if isinstance(previous, dict) else None
            if (not isinstance(old_command, list) or not old_command
                    or previous.get("type") != "local"
                    or not is_package_launch(old_command[0], old_command[1:], entry)):
                raise ValueError(f"{config} already has a different {NAME} server. Rename or remove that entry first.")
            if old_command == server["command"]:
                print(f"  Server already configured in {config}")
                return root
            server_start, _ = dict(json_members(source, start))[NAME]
            value_start, value_end = dict(json_members(source, server_start))["command"]
            updated = original[:value_start] + json.dumps(server["command"], ensure_ascii=False) + original[value_end:]
            previous["command"] = server["command"]

    if json.loads(plain_json(updated)) != settings:
        raise ValueError(f"Could not safely add {NAME} to {config}.")
    atomic_write(config, updated.encode("utf-8"))
    print(f"  Configured {config}")
    return root


def existing_mcp_format(config):
    if not config.is_file():
        return None
    try:
        if config.suffix == ".toml":
            settings = tomllib.loads(config.read_text(encoding="utf-8"))
            return "toml" if isinstance(settings.get("mcp_servers"), dict) else None
        if config.suffix in {".json", ".jsonc"}:
            raw = config.read_text(encoding="utf-8-sig")
            settings = json.loads(plain_json(raw) if config.suffix == ".jsonc" else raw)
            if isinstance(settings, dict) and isinstance(settings.get("mcpServers"), dict):
                return "mcpServers"
            if (config.stem in {"mcp", ".mcp", "mcp-config"} and isinstance(settings, dict)
                    and isinstance(settings.get("servers"), dict)):
                return "servers"
    except (OSError, ValueError):
        return None
    return None


def install_other(home, app, config, entry, *, interactive=False):
    if config is None:
        bases = [path_setting("XDG_CONFIG_HOME", home / ".config"), home / "Library" / "Application Support"]
        if os.environ.get("APPDATA"):
            bases.append(Path(os.environ["APPDATA"]))
        folders = [home / f".{app}", *(base / app for base in bases)]
        filenames = ("mcp.json", "mcp.jsonc", ".mcp.json", "mcp-config.json", "mcp-config.jsonc", "settings.json",
                     "settings.jsonc", "config.json", "config.jsonc", "config.toml")
        candidates = dict.fromkeys((folder / name).resolve() for folder in folders for name in filenames)
        matches = [path for path in candidates if existing_mcp_format(path)]
        if len(matches) == 1:
            config = matches[0]
        else:
            message = f"Enter the path to the MCP config file used by {app}."
            if matches:
                message += "\nPossible files:\n" + "\n".join(str(path) for path in matches)
            if not interactive:
                raise ValueError(message + "\nUse --other-config PATH.")
            print(message)
            location = input("MCP config path: ").strip()
            if not location:
                raise ValueError("Enter an existing MCP config file to set up this app.")
            config = Path(location).expanduser()

    config_format = existing_mcp_format(config)
    if config_format == "mcpServers":
        install_json(config, entry)
    elif config_format == "servers":
        install_json(config, {**entry, "type": "stdio"}, server_key="servers")
    elif config_format == "toml":
        install_toml(config, entry)
    else:
        raise ValueError(f"{config} needs a compatible MCP server section in JSON, JSONC, or TOML.")


def install_hermes(path, entry):
    """Use JSON-compatible YAML for new configs. Preserve existing YAML outside our entry."""
    path = path.resolve()
    original = path.read_bytes().decode("utf-8-sig") if path.exists() else ""
    if not original.strip():
        atomic_write(path, (json.dumps({"mcp_servers": {NAME: entry}}, indent=2) + "\n").encode())
        print(f"  Configured {path}")
        return
    try:
        json.loads(original)
    except ValueError:
        pass
    else:
        install_json(path, entry, server_key="mcp_servers")
        return

    try:
        import yaml
    except ImportError:
        raise ValueError("Editing existing Hermes YAML requires PyYAML. Run the installer "
                         "with a Python environment containing PyYAML.") from None

    def mapping_node(node, key):
        if not isinstance(node, yaml.MappingNode):
            raise ValueError(f"Expected a YAML mapping in {path}.")
        matches = [value for field, value in node.value if field.value == key]
        if len(matches) > 1:
            raise ValueError(f"Duplicate {key} in {path}.")
        return matches[0] if matches else None

    def insert(node, key, value):
        data = json.dumps(value, ensure_ascii=False)
        if node.flow_style:
            pos = node.start_mark.index + 1
            field = f'"{key}": {data}' + (", " if node.value else "")
        else:
            pos = node.start_mark.index
            field = f"{key}: {data}\n" + " " * node.start_mark.column
        return original[:pos] + field + original[pos:]

    try:
        if any(isinstance(token, yaml.tokens.AliasToken) for token in yaml.scan(original)):
            raise ValueError(f"Cannot safely edit shared YAML aliases in {path}.")
        root = yaml.compose(original, Loader=yaml.SafeLoader)
        settings = yaml.safe_load(original)
        if root is None:
            updated = original + "\nmcp_servers: " + json.dumps({NAME: entry}) + "\n"
            settings = {"mcp_servers": {NAME: entry}}
        else:
            section = mapping_node(root, "mcp_servers")
            servers = settings.setdefault("mcp_servers", {})
            if section and servers is None:
                data = json.dumps({NAME: entry}, ensure_ascii=False)
                updated = original[:section.start_mark.index] + " " + data + original[section.end_mark.index:]
                settings["mcp_servers"] = {NAME: entry}
            elif not isinstance(servers, dict):
                raise ValueError(f"Expected an mcp_servers mapping in {path}.")
            else:
                node = mapping_node(section, NAME) if section else None
                if NAME in servers:
                    old = servers[NAME]
                    if (node is None or not isinstance(old, dict)
                            or not is_package_launch(old.get("command"), old.get("args"), entry)):
                        raise ValueError(f"{path} already has a different {NAME} server.")
                    entry = {**old, **entry}
                    if old == entry:
                        print(f"  Server already configured in {path}")
                        return
                    updated = (original[:node.start_mark.index] + json.dumps(entry, ensure_ascii=False)
                               + "\n" + " " * node.end_mark.column + original[node.end_mark.index:])
                elif section:
                    updated = insert(section, NAME, entry)
                else:
                    updated = insert(root, "mcp_servers", {NAME: entry})
                servers[NAME] = entry
        if yaml.safe_load(updated) != settings:
            raise ValueError(f"Could not safely update {path}.")
    except (yaml.YAMLError, TypeError, RecursionError):
        raise ValueError(f"Could not safely parse Hermes YAML in {path}.") from None
    atomic_write(path, updated.encode("utf-8"))
    print(f"  Configured {path}")


def install_client(client, vault, *, options=(), other_app=None, other_config=None, interactive=False):
    home = Path.home()
    entry = {"command": sys.executable, "args": [str(PACKAGE / "server.py"), str(vault), *options]}
    if client == "codex":
        install_skills(home / ".agents" / "skills")
        install_toml(path_setting("CODEX_HOME", home / ".codex") / "config.toml", entry)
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
    elif client == "hermes":
        root = path_setting("HERMES_HOME", home / ".hermes")
        install_hermes(root / "config.yaml", entry)
        install_skills(root / "skills")
    elif client == "kimi":
        root = path_setting("KIMI_CODE_HOME", home / ".kimi-code")
        install_json(root / "mcp.json", entry)
        install_skills(root / "skills")
    elif client == "grok":
        root = path_setting("GROK_HOME", home / ".grok")
        install_toml(root / "config.toml", entry)
        install_skills(root / "skills")
    elif client == "grok-bot":
        print("  Manual setup only. Grok Bot runs stdio on its cloud computer, shared across "
              "your Bots. Use paths on that computer. Nothing was uploaded or registered.")
        print(f"  Server name: {NAME}")
        print("  Stdio command:", shlex.join([entry["command"], *entry["args"]]))
    elif client == "copilot":
        root = path_setting("COPILOT_HOME", home / ".copilot")
        install_json(root / "mcp-config.json", {**entry, "type": "stdio", "tools": ["*"]})
        install_skills(root / "skills")
    elif client == "opencode":
        root = install_opencode(home, entry)
        install_skills(root / "skills")
    elif client == "other":
        install_other(home, other_app, other_config, entry, interactive=interactive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    vault_options = parser.add_mutually_exclusive_group()
    vault_options.add_argument("--vault", type=Path, help="Existing vault or a folder inside it.")
    vault_options.add_argument("--new-vault", type=Path, help="Create a new vault folder here.")
    parser.add_argument("--extra-vault", action="append", type=Path, default=[],
                        help="Allow another existing vault or subfolder. Repeat as needed.")
    parser.add_argument("--vaults-dir", type=Path,
                        help="Allow vault creation and discovery of direct children containing .obsidian.")
    parser.add_argument("--client", action="append", choices=CLIENT_CHOICES,
                        help="Repeat to select multiple apps or use all for the listed integrations.")
    parser.add_argument("--other-app", help="App or command name to find when using --client other.")
    parser.add_argument("--other-config", type=Path, help="Existing MCP config file to use with --client other.")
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
            if not args.vaults_dir and not args.extra_vault:
                parent = input("Allow creating vaults and accessing all direct child vaults with "
                               ".obsidian under which folder? [Enter for single vault] ").strip()
                if parent:
                    args.vaults_dir = Path(parent)
        selected = args.client
        if selected is None:
            print(f"Apps: {', '.join((*CLIENTS, 'grok-bot (manual)', 'other'))}")
            prompt = "Enter app names separated by spaces [all local integrations]: "
            selected = input(prompt).lower().split() or ["all"]
        if not set(selected) <= set(CLIENT_CHOICES):
            raise ValueError(f"Choose from {', '.join((*CLIENTS, 'other', 'all'))}.")
        other_app = None
        other_config = args.other_config.expanduser().resolve() if args.other_config else None
        if "other" in selected:
            if args.other_app or other_config is None:
                name = args.other_app or input("App or command name: ")
                other_app = re.sub(r"[\s_]+", "-", name.strip().lower())
                if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", other_app):
                    raise ValueError("Enter the app or command name using letters, numbers, spaces, or hyphens.")
        elif args.other_app or other_config:
            raise ValueError("Use --client other with --other-app or --other-config.")
        options = []
        for extra in args.extra_vault:
            extra = extra.expanduser().resolve()
            if not extra.is_dir():
                raise ValueError(f"Extra vault does not exist: {extra}")
            options.extend(["--extra-vault", str(extra)])
        if args.vaults_dir:
            parent = args.vaults_dir.expanduser().resolve()
            if not parent.is_dir():
                raise ValueError(f"Vaults directory does not exist: {parent}")
            options.extend(["--vaults-dir", str(parent)])
        vault = vault.expanduser().resolve()
        if create:
            vault.mkdir(parents=True, exist_ok=False)
            print(f"Created {vault}. In Obsidian, use Open folder as vault and select it.")
        elif not vault.is_dir():
            raise ValueError(f"Vault directory does not exist: {vault}")
    except (OSError, ValueError, EOFError) as error:
        parser.exit(1, f"Setup: {error or 'Supply a vault and clients, or run setup interactively.'}\n")

    failed = False
    targets = {}
    choices = (*CLIENTS, *selected) if "all" in selected else selected
    for choice in choices:
        if choice == "all":
            continue
        if choice == "other" and other_config is None:
            known_client = client_name(other_app)
            if known_client in CLIENTS.values() or known_client == "grok-bot":
                targets.setdefault(known_client, other_app)
                continue
        targets.setdefault(client_name(choice), choice)
    for client, choice in targets.items():
        print(f"Setting up {choice}", flush=True)
        try:
            install_client(client, vault, options=options, other_app=other_app, other_config=other_config,
                           interactive=args.other_app is None and args.other_config is None)
        except (OSError, ValueError, EOFError) as error:
            print(f"  {error or 'Setup could not read the MCP config path.'}", file=sys.stderr)
            failed = True
    if set(targets) - {"grok-bot"}:
        print("Restart the configured apps or start a new local session.")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
