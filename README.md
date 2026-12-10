# Obsidian Notes MCP

Connect a local AI client to Markdown notes in an Obsidian vault. Every client you configure with the same folder sees the same files. The package uses Python 3.11 or later and has no third-party Python dependencies.

## Choose a vault and an app

Extract the ZIP to a folder you will keep. Open a terminal in that folder and run `python3 install.py` on macOS or Linux, or `py -3 install.py` on Windows. The installer asks which folder and clients to configure. Close those clients before setup so they can reload the settings when you reopen them.

You can also specify your choices directly.

```sh
python3 install.py --vault "/path/to/Existing Vault" --client all
python3 install.py --new-vault "/path/to/New Vault" --client codex --client gemini
```

- To use an existing vault, select its root or a specific subfolder you want the AI to access.
- To create a new vault, choose a new folder. In Obsidian, open the vault switcher, choose **Open folder as vault**, and select that folder. If you need to rerun setup for it, choose the existing vault option.
- If you move the extracted package, run setup again. Each client uses the absolute script path in its configuration. Remove the old `obsidian-notes` entry first if setup reports a name conflict.

## Codex desktop, CLI, and IDE

Choose `codex` in the installer to configure all local Codex clients on the same computer. Setup writes the shared Codex config and installs both writing skills. The Codex CLI is optional. [Codex MCP documentation](https://learn.chatgpt.com/docs/extend/mcp)

```sh
python3 install.py --vault "/path/to/Existing Vault" --client codex
```

In the desktop app, restart and look for `obsidian-notes` under **Settings → MCP servers**. Open a local Codex chat and type `/mcp` to confirm the connection. If you use the CLI, run `codex mcp list`.

## ChatGPT Classic (regular Chat)

Regular Chat uses a private custom plugin. Set it up in ChatGPT on the web. You can choose the same vault as Codex. [ChatGPT custom MCP documentation](https://developers.openai.com/api/docs/guides/custom-mcp-server)

```sh
python3 install.py --vault "/path/to/Existing Vault" --client chatgpt-classic
```

1. Install OpenAI’s `tunnel-client` and obtain a tunnel ID and runtime key for a workspace that permits custom MCP plugins. The installer prints your vault's local launch command. Use it as the single value for `--mcp-command` when setting up the local stdio tunnel profile. [Secure MCP Tunnel setup](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
2. Run `tunnel-client doctor --profile <your-profile> --explain`, then `tunnel-client run --profile <your-profile>`. Keep it running while using the plugin.
3. In ChatGPT on the web, choose **Plugins → Add custom MCP server**, select **Tunnel**, and choose your tunnel. Create and install the private plugin, then select it in a regular Chat and try a tool call.

The installer prints the connection details. You finish the tunnel and plugin setup in your account. The vault stays on your computer, and tool results sent through the tunnel reach OpenAI. Use the prompt below for note-writing guidance in Classic. The two bundled local skills install with the local clients listed here.

## Other local clients

| `--client` | Local client | Setup and verification |
| --- | --- | --- |
| `claude` | Claude Desktop | Writes the local MCP configuration. Restart Claude Desktop and check **Connectors**. For the skills, import the two ZIPs in `claude-skills/` under **Customize → Skills**, if custom skill imports are available on your account. |
| `claude-code` | Claude Code | Installs the user MCP entry and both skills. Check `/mcp` in a local session. |
| `gemini` | Gemini CLI | Installs the user MCP entry and both skills. Check `/mcp` and `/skills list` from a trusted local project. |
| `copilot` | GitHub Copilot CLI and the Copilot harness in VS Code | Installs the Copilot user MCP entry and both skills. Check `/mcp` in the CLI or the Copilot harness in VS Code. |
| `opencode` | OpenCode desktop and terminal | Installs the local MCP server and both writing skills. See [OpenCode setup](#opencode-desktop-and-terminal). |

`--client all` configures the local clients in the table and Codex. Select `chatgpt-classic` explicitly for regular Chat. Setup preserves unrelated settings in existing config files. The server name is `obsidian-notes`.

## OpenCode desktop and terminal

Choose `opencode` in the installer, or run the command below. The installer writes your global OpenCode configuration and installs both writing skills. It supports both OpenCode V1 and V2 and preserves comments in `opencode.jsonc`. [OpenCode config and MCP docs](https://opencode.ai/docs/mcp-servers/) · [V1 compatibility](https://opencode.ai/docs/migrate-v1/)

```sh
python3 install.py --vault "/path/to/Existing Vault" --client opencode
```

Restart OpenCode and open a local project session. Check that `obsidian-notes` is connected in the desktop app's Extensions menu or by running `opencode mcp list` from the same project folder. Then try the sample prompt below. [OpenCode skills](https://opencode.ai/docs/skills/)

## Try it

> Use the Obsidian notes tools to create a folder called `MCP Demo`, write `MCP Demo/First Note.md` with a heading and a short checklist, and read the new note back.

Open `MCP Demo/First Note.md` in Obsidian to verify it. The **obsidian-write-note** skill guides new notes. **obsidian-edit-note** guides targeted edits. Both skills are optional for tool use.

The server provides `create_folder`, `list_folder`, `read_note`, and `write_note`. Omit `expected_revision` to create a note. For edits, pass the `revision` returned by `read_note` as `expected_revision`. If another MCP write changed the note in the meantime, the server returns a conflict and retains the current version. The revision check also detects edits saved in Obsidian before the check. Notes must be UTF-8 Markdown files of at most 1 MiB.

## Where the data goes

The server runs on the same machine as the MCP client and uses standard input and output. It does not host your vault or make network calls. A cloud AI client can send prompts and tool results, including note text, to its provider. Select a subfolder if you want to limit the notes the server can access. The server skips hidden files, symbolic links and non-Markdown files. Use a vault folder you control.

Classic uses the private tunnel described above. Other remotely hosted AI sessions need a connection reachable from their own environment.

## Build the ZIP from source

Run `python3 package.py` to create `dist/obsidian-notes-mcp.zip` with both Claude skill imports included.
