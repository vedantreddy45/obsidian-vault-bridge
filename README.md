# Obsidian Notes MCP

Connect a local AI client to Markdown notes in an Obsidian vault. Every client you configure with the same folder sees the same files. The package uses Python 3.11 or later and has no third-party Python dependencies.

## Set up a vault and your clients

Extract the ZIP to a folder you will keep. Open a terminal in that folder and run `python3 install.py` on macOS or Linux, or `py -3 install.py` on Windows. The installer asks which folder and clients to configure. Close those clients before setup so they can reload the settings when you reopen them.

You can also specify your choices directly.

```sh
python3 install.py --vault "/path/to/Existing Vault" --client all
python3 install.py --new-vault "/path/to/New Vault" --client codex --client gemini
```

- To use an existing vault, select its root or a specific subfolder you want the AI to access.
- To create a new vault, choose a new folder. In Obsidian, open the vault switcher, choose **Open folder as vault**, and select that folder. If you need to rerun setup for it, choose the existing vault option.
- If you move the extracted package, run setup again. Each client uses the absolute script path in its configuration. Remove the old `obsidian-notes` entry first if setup reports a name conflict.

| `--client` | Local client | Setup and verification |
| --- | --- | --- |
| `codex` | ChatGPT desktop app in local Codex mode, Codex CLI, and Codex IDE extension | Setup writes the shared Codex config and installs both skills. The Codex CLI is optional. In the desktop app, restart and check **Settings → MCP servers** for `obsidian-notes`. |
| `claude` | Claude Desktop | Writes the local MCP configuration. Restart Claude Desktop and check **Connectors**. For the skills, import the two ZIPs in `claude-skills/` under **Customize → Skills**, if custom skill imports are available on your account. |
| `claude-code` | Claude Code | Installs the user MCP entry and both skills. Check `/mcp` in a local session. |
| `gemini` | Gemini CLI | Installs the user MCP entry and both skills. Check `/mcp` and `/skills list` from a trusted local project. |
| `copilot` | GitHub Copilot CLI and the Copilot harness in VS Code | Installs the Copilot user MCP entry and both skills. Check `/mcp` in the CLI or the Copilot harness in VS Code. |

`--client all` configures all five entries, including both Claude apps. Setup preserves unrelated settings in existing config files. If it reports a malformed JSON file, add the printed MCP entry manually once the file is valid. The server name is `obsidian-notes`.

## Try it

> Use the Obsidian notes tools to create a folder called `MCP Demo`, write `MCP Demo/First Note.md` with a heading and a short checklist, and read the new note back.

Open `MCP Demo/First Note.md` in Obsidian to verify it. The **obsidian-write-note** skill guides new notes. **obsidian-edit-note** guides targeted edits. Both skills are optional for tool use.

The server provides `create_folder`, `list_folder`, `read_note`, and `write_note`. Omit `expected_revision` to create a note. For edits, pass the `revision` returned by `read_note` as `expected_revision`. If another MCP write changed the note in the meantime, the server returns a conflict and retains the current version. The revision check also detects edits saved in Obsidian before the check. Notes must be UTF-8 Markdown files of at most 1 MiB.

## Where the data goes

The server runs on the same machine as the MCP client and uses standard input and output. It does not host your vault or make network calls. A cloud AI client can send prompts and tool results, including note text, to its provider. Select a subfolder if you want to limit the notes the server can access. The server skips hidden files, symbolic links and non-Markdown files. Use a vault folder you control.

These instructions apply to the local clients listed above. A browser-only or remotely hosted AI session needs a connection that is reachable from its own environment.

## Build the ZIP from source

Run `python3 package.py` to create `dist/obsidian-notes-mcp.zip` with both Claude skill imports included.
