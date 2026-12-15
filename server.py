"""Local Markdown tools exposed over MCP stdio."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_NOTE = 1024 * 1024
MAX_MESSAGE = 8 * MAX_NOTE
LOCK_NAME = ".obsidian-notes-mcp.lock"
INVALID_NAME = re.compile(r'[<>:"\\|?*\x00-\x1f]')
RESERVED_NAME = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])", re.I)


class NoteError(ValueError):
    pass


def check_component(name):
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        raise NoteError("Use a valid Unicode path.") from None
    if (not name or name.startswith(".") or name.endswith((".", " "))
            or INVALID_NAME.search(name) or RESERVED_NAME.fullmatch(name.split(".")[0])):
        raise NoteError("Use a vault-relative path with ordinary names and forward slashes.")


def check_link(info):
    reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    if stat.S_ISLNK(info.st_mode) or reparse:
        raise NoteError("Symbolic links and Windows reparse points are outside the supported vault layout.")


def note_bytes(content):
    if not isinstance(content, str):
        raise NoteError("content must be a string.")
    try:
        data = content.encode("utf-8")
    except UnicodeEncodeError:
        raise NoteError("Use valid Unicode Markdown.") from None
    if len(data) > MAX_NOTE:
        raise NoteError("Notes must be at most 1 MiB in UTF-8.")
    return data


class Vault:
    def __init__(self, path):
        self.root = Path(path).resolve(strict=True)
        if not self.root.is_dir():
            raise NoteError("Choose an existing directory as the vault root.")

    def path(self, relative, *, note=False, create_folders=False):
        if not isinstance(relative, str):
            raise NoteError("path must be a string.")
        components = relative.split("/")
        for component in components:
            check_component(component)
        if note and not relative.lower().endswith(".md"):
            raise NoteError("Use a .md path for a Markdown note.")

        target = self.root
        for index, component in enumerate(components):
            target = target / component
            is_folder = create_folders or index < len(components) - 1
            if create_folders:
                target.mkdir(exist_ok=True)
            try:
                info = target.lstat()
            except FileNotFoundError:
                if is_folder:
                    raise
                return target
            check_link(info)
            if is_folder and not stat.S_ISDIR(info.st_mode):
                raise NoteError("A parent path must be a folder.")
            if note and not is_folder and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
                raise NoteError("A note must be a regular Markdown file without hard links.")
        return target

    @contextmanager
    def write_lock(self):
        # All instances for this vault serialize writes, including revision checks.
        path = self.root / LOCK_NAME
        try:
            info = path.lstat()
        except FileNotFoundError:
            pass
        else:
            check_link(info)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise NoteError("The vault lock must be a regular file without hard links.")
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(path, flags, 0o600), "r+b") as lock:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def create_folder(self, path):
        self.path(path, create_folders=True)
        return {"path": path}

    def list_folder(self, path=""):
        folder = self.path(path) if path else self.root
        if not folder.is_dir():
            raise NoteError("Choose an existing folder.")
        entries = []
        for entry in sorted(folder.iterdir(), key=lambda item: (item.name.casefold(), item.name)):
            try:
                check_component(entry.name)
                info = entry.lstat()
                check_link(info)
            except (NoteError, FileNotFoundError):
                continue
            if stat.S_ISDIR(info.st_mode):
                kind = "folder"
            elif entry.suffix.lower() == ".md" and stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                kind = "note"
            else:
                continue
            entries.append({"path": entry.relative_to(self.root).as_posix(), "type": kind})
        return {"path": path, "entries": entries}

    def read_note(self, path):
        target = self.path(path, note=True)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(target, flags), "rb") as note:
            info = os.fstat(note.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise NoteError("A note must be a regular Markdown file without hard links.")
            data = note.read(MAX_NOTE + 1)
        if len(data) > MAX_NOTE:
            raise NoteError("Notes must be at most 1 MiB in UTF-8.")
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            raise NoteError("This note is not valid UTF-8.") from None
        return {"path": path, "content": content, "revision": sha256(data).hexdigest()}

    def write_note(self, path, content, expected_revision=None):
        data = note_bytes(content)
        with self.write_lock():
            target = self.path(path, note=True)
            if expected_revision is None:
                if target.exists():
                    raise NoteError("The note already exists. Read it before updating it.")
                note = target.open("xb")
                try:
                    with note:
                        note.write(data)
                except OSError:
                    target.unlink(missing_ok=True)
                    raise
            else:
                if self.read_note(path)["revision"] != expected_revision:
                    raise NoteError("The note changed. Read it again and merge your edit.")
                self.replace_note(target, data)
        return {"path": path, "revision": sha256(data).hexdigest()}

    @staticmethod
    def replace_note(target, data):
        mode = stat.S_IMODE(target.stat().st_mode)
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".obsidian-mcp-", delete=False) as note:
            staged = Path(note.name)
        try:
            staged.write_bytes(data)
            staged.chmod(mode)
            staged.replace(target)
        finally:
            staged.unlink(missing_ok=True)


class Vaults:
    def __init__(self, default, extra=(), directory=None):
        self.default = Vault(default)
        self.active = self.default.root
        self.configured = [self.active, *(Vault(path).root for path in extra)]
        self.directory = Vault(directory).root if directory else None

    @staticmethod
    def check_root(path):
        info = path.lstat()
        check_link(info)
        if not stat.S_ISDIR(info.st_mode) or path.resolve(strict=True) != path:
            raise NoteError("Vault directory changed. Check the configured path.")

    def available(self):
        roots = dict.fromkeys(self.configured)
        if self.directory:
            self.check_root(self.directory)
            for path in self.directory.iterdir():
                try:
                    check_component(path.name)
                    self.check_root(path)
                    self.check_root(path / ".obsidian")
                except (NoteError, OSError):
                    continue
                roots[path] = None
        return list(roots)

    def list_vaults(self):
        return {"active": str(self.active), "default": str(self.default.root),
                "vaults": [{"name": path.name, "path": str(path)} for path in self.available()],
                "creation_directory": str(self.directory) if self.directory else None}

    def select(self, vault=None):
        if vault is None and self.active in self.configured:
            root = self.active
        else:
            key = str(self.active) if vault is None else vault
            matches = [path for path in self.available()
                       if str(path) == key or path.name.casefold() == key.casefold()]
            if len(matches) > 1:
                raise NoteError("Ambiguous vault name. Use the exact path from list_vaults.")
            if not matches:
                raise NoteError("Unknown vault. Use list_vaults or add it with install.py --extra-vault.")
            root = matches[0]
        self.check_root(root)
        return Vault(root)

    def switch_vault(self, vault):
        self.active = self.select(vault).root
        return {"active": str(self.active)}

    def create_vault(self, name):
        if not self.directory:
            raise NoteError("Enable creation with install.py --vaults-dir.")
        if "/" in name or name != name.strip():
            raise NoteError("Use a single folder name.")
        check_component(name)
        if any(path.name.casefold() == name.casefold() for path in self.available()):
            raise NoteError("A vault with this name already exists.")
        root = self.directory / name
        root.mkdir()
        try:
            (root / ".obsidian").mkdir()
        except OSError:
            root.rmdir()
            raise
        return {"vault": str(root), "active": str(self.active),
                "next": "In Obsidian, choose Open folder as vault and select the new folder."}


PATH = {"type": "string", "description": "A vault-relative path using forward slashes."}
TOOLS = {
    "create_folder": ("Create a vault folder and any missing parents.", {"path": PATH}, ["path"]),
    "list_folder": ("List the direct children of a vault folder. Omit path for the vault root.",
                    {"path": PATH}, []),
    "read_note": ("Read a Markdown note and return its revision for edits.", {"path": PATH}, ["path"]),
    "write_note": ("Create a Markdown note, or update it using the revision returned by read_note.", {
        "path": PATH,
        "content": {"type": "string", "description": "The full Markdown content."},
        "expected_revision": {"type": "string", "description": "Omit when creating a note. Supply the most recent read_note revision when editing."},
    }, ["path", "content"]),
}


VAULT = {"type": "string", "description": "Vault name or exact path from list_vaults."}
NOTE_TOOLS = frozenset(TOOLS)
for _, properties, _ in TOOLS.values():
    properties["vault"] = {**VAULT, "description": VAULT["description"] + " Omit for the active vault."}
TOOLS.update({
    "list_vaults": ("List allowed vaults, active vault and creation directory.", {}, []),
    "switch_vault": ("Change the active vault for this MCP server process.", {"vault": VAULT}, ["vault"]),
    "create_vault": ("Create a new vault in the configured directory. Leaves the active vault unchanged.",
                     {"name": {"type": "string", "description": "Single folder name."}}, ["name"]),
})


def tools_list():
    return {"tools": [
        {"name": name, "description": description, "inputSchema": {
            "type": "object", "properties": properties, "required": required, "additionalProperties": False,
        }, "annotations": {"readOnlyHint": name in {"list_folder", "read_note", "list_vaults"}, "openWorldHint": False}}
        for name, (description, properties, required) in TOOLS.items()
    ]}


def call_tool(vault, params):
    name = params.get("name")
    if not isinstance(name, str) or name not in TOOLS:
        raise NoteError("Unknown tool name.")
    arguments = params.get("arguments", {})
    _, properties, required = TOOLS[name]
    if (not isinstance(arguments, dict) or not set(required) <= arguments.keys()
            or not arguments.keys() <= properties.keys()
            or not all(isinstance(value, str) for value in arguments.values())):
        raise NoteError("Invalid tool arguments. Check the tool schema.")
    try:
        if name in NOTE_TOOLS:
            arguments = arguments.copy()
            vault = vault.select(arguments.pop("vault", None))
        result = getattr(vault, name)(**arguments)
    except OSError as error:
        result = {"content": [{"type": "text", "text": error.strerror or type(error).__name__}], "isError": True}
    except NoteError as error:
        result = {"content": [{"type": "text", "text": str(error)}], "isError": True}
    else:
        result = {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}
    return result


def reply(request_id, *, result=None, error=None):
    message = {"jsonrpc": "2.0", "id": request_id}
    if error:
        message["error"] = {"code": error[0], "message": error[1]}
    else:
        message["result"] = result
    # MCP stdio uses UTF-8 regardless of the user's console encoding.
    sys.stdout.buffer.write((json.dumps(message) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def serve(vault):
    while line := sys.stdin.buffer.readline(MAX_MESSAGE + 1):
        if len(line) > MAX_MESSAGE:
            while line and not line.endswith(b"\n"):
                line = sys.stdin.buffer.readline(MAX_MESSAGE + 1)
            reply(None, error=(-32700, "Message exceeds the server's size limit."))
            continue
        try:
            message = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            reply(None, error=(-32700, "Invalid JSON."))
            continue
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            reply(None, error=(-32600, "Invalid request."))
            continue
        if "id" not in message:
            continue
        request_id = message["id"]
        params = message.get("params", {})
        if not isinstance(params, dict):
            reply(request_id, error=(-32602, "params must be an object."))
            continue
        match message["method"]:
            case "initialize":
                version = params.get("protocolVersion")
                reply(request_id, result={
                    "protocolVersion": version if version in PROTOCOLS else PROTOCOLS[0],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "obsidian-notes", "version": "0.2.0"},
                })
            case "ping":
                reply(request_id, result={})
            case "tools/list":
                reply(request_id, result=tools_list())
            case "tools/call":
                try:
                    reply(request_id, result=call_tool(vault, params))
                except NoteError as error:
                    reply(request_id, error=(-32602, str(error)))
            case _:
                reply(request_id, error=(-32601, "Method not found."))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", help="The vault directory to expose.")
    parser.add_argument("--extra-vault", action="append", default=[])
    parser.add_argument("--vaults-dir")
    args = parser.parse_args()
    try:
        serve(Vaults(args.vault, args.extra_vault, args.vaults_dir))
    except (OSError, NoteError) as error:
        parser.exit(1, f"Obsidian MCP: {error}\n")
