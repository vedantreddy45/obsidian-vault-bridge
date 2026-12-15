# Obsidian Vault Bridge

Connect a local AI assistant to your Obsidian Markdown notes through the Model Context Protocol (MCP). Give it access to one folder, several named vaults, or a directory where it can discover and create vaults.

[Install](#install) · [Choose vault access](#choose-vault-access) · [Example prompts](#example-prompts) · [Supported apps](#supported-apps) · [Tool reference](#tool-reference) · [Troubleshooting](#troubleshooting)

## Install

1. Install Python 3.11 or later. The bridge uses the Python standard library. Updating an existing Hermes YAML configuration may also require PyYAML.
2. [Download the ZIP](https://github.com/vedantreddy45/obsidian-vault-bridge/raw/main/dist/obsidian-vault-bridge.zip) and extract it somewhere permanent. Your AI app launches `server.py` from this folder.
3. Close the apps you want to configure. Open a terminal in the folder containing `install.py`. Run `python3 install.py` on macOS or Linux, or `py -3 install.py` on Windows.
4. Choose `e` for an existing vault or subfolder, or `n` to create a new folder. Enter its path. This becomes the default vault.
5. Press Enter at the parent folder prompt to keep access limited to that folder. To enable discovery and creation, enter a dedicated parent directory containing your vaults.
6. Enter one or more [app names](#supported-apps) separated by spaces. **Pressing Enter at the app prompt configures all local integrations.**
7. Reopen your app and ask “List my Obsidian vaults and tell me which one is active.”

For a new vault, choose **Open folder as vault** in Obsidian and select the created folder. Switching vaults in chat changes where the bridge works. It leaves the Obsidian window alone.

## Choose vault access

The examples use macOS or Linux shell syntax. Replace the sample paths with your own. Run only the command for the setup you want. **Rerunning setup replaces the vault selection for the chosen client.** Include every extra vault and parent directory you want to keep, then restart the client.

### Use one existing vault

```sh
python3 install.py --client codex --vault "$HOME/Obsidian/Main"
```

To change the default permanently, rerun this command with a different path. To return to single-vault access, omit both `--extra-vault` and `--vaults-dir`.

### Limit access to a subfolder

```sh
python3 install.py --client codex --vault "$HOME/Obsidian/Main/Projects"
```

The selected folder becomes the root. Ask for `Roadmap.md` to access `Projects/Roadmap.md`. Leave the parent directory prompt blank during interactive setup to retain this limit.

### Create a new default vault during setup

```sh
python3 install.py --client codex --new-vault "$HOME/Obsidian/Study"
```

The installer creates missing parent folders. The final folder must be new. Use `--vault` instead of `--new-vault` on subsequent runs.

### Allow specific vaults without enabling creation

```sh
python3 install.py --client codex --vault "$HOME/Obsidian/Main" \
  --extra-vault "$HOME/Obsidian/Work" --extra-vault "$HOME/Archives/Study"
```

Repeat `--extra-vault` for each additional existing vault or subfolder. These folders can be anywhere and do not need an `.obsidian` directory. You can still create notes and folders inside them.

### Discover existing vaults and create new ones in chat

```sh
python3 install.py --client codex --vault "$HOME/Obsidian/Main" \
  --vaults-dir "$HOME/Obsidian"
```

Choose an existing parent directory dedicated to vaults. The bridge can create new vaults there and access **all current and future direct child folders containing an `.obsidian` directory**. Discovery skips hidden folders and symbolic links. It does not scan recursively. You can combine this option with `--extra-vault` to include a vault elsewhere.

For example, with the setup above, `Work` appears automatically. To include `Study`, add `--extra-vault "$HOME/Obsidian/Archive/Study"`.

```text
Obsidian/
├── Main/.obsidian/
├── Work/.obsidian/
├── Archive/Study/.obsidian/
└── Downloads/
```

The Windows PowerShell equivalent is

```powershell
py -3 install.py --client codex --vault "$HOME\Obsidian\Main" --vaults-dir "$HOME\Obsidian"
```

## Example prompts

The examples assume the named vaults are available. You can always start by asking which vaults the bridge can access.

| Goal | Ask your assistant |
| --- | --- |
| Check access | “List my vaults, their paths, the active vault, the default vault and where new vaults can be created.” |
| Switch vaults | “Switch to Work and show me its top-level folders and notes.” |
| Use a vault once | “Read Tasks.md in Main without changing the active vault.” |
| Return to the default | “Check which vault is the default and switch back to it.” |
| Create a vault | “Create a vault called Research and tell me its path. Keep my current vault active.” |
| Set up a new workspace | “Create a vault called Study, switch to it, create Courses/Math and write Courses/Math/Index.md with a reading checklist.” |
| Locate a note | “List the Projects folder in Work, then check its subfolders for Roadmap.md.” |
| Read and summarize | “Read Meetings/Planning.md and summarize open questions and decisions here.” |
| Create folders | “Create Projects/Website/Meetings in Work.” |
| Capture a new note | “Save these meeting notes as Meetings/Kickoff.md. Include decisions and action items with the owners I mentioned.” |
| Append to a note | “Add these tasks to the checklist in Tasks.md. Keep completed tasks intact.” |
| Edit or reorganize | “Group the headings in Research.md by topic. Preserve frontmatter, links, embeds and block IDs.” |
| Link existing notes | “Read Index.md and add links to the project notes in Projects using Obsidian wikilinks.” |
| Compare vaults | “Compare Goals.md in Main and Work. Show me overlapping deadlines without editing either note.” |
| Copy a note | “Copy Templates/Weekly.md from Main to Templates/Weekly.md in Work. Create the destination folder if needed and stop if the note exists.” |

**Which vault gets the next write?** A switch lasts for the current MCP server process. Clients sharing that process share its selection. A restart restores the configured default. For a one-off task, name the vault explicitly. For two vaults with the same name, use the exact path returned by `list_vaults`.

## Supported apps

| App | Setup name |
| --- | --- |
| ChatGPT Desktop in Codex mode | `chatgpt-desktop` |
| Codex Desktop, CLI or IDE extension | `codex-desktop`, `codex-cli`, `codex-ide-extension` |
| Claude Desktop | `claude-desktop` |
| Claude Code CLI | `claude-cli` |
| Gemini CLI | `gemini-cli` |
| Hermes Agent | `hermes-agent` or `hermes` |
| Kimi Code CLI | `kimi-code`, `kimicode` or `kimi` |
| Grok Build CLI | `grok-cli` or `grok-build` |
| Grok Bot (manual cloud setup) | `grok-bot` or `grokbot` |
| GitHub Copilot CLI or VS Code | `copilot-cli`, `copilot-vscode` |
| OpenCode Desktop or CLI | `opencode-desktop`, `opencode-cli` |
| Another local MCP app | `other` |

To configure multiple apps, repeat `--client`. Use `--client all` for all local integrations except `other`. Grok Bot requires explicit selection. Apps sharing a configuration, such as Codex Desktop and Codex CLI, use the same vault settings.

```sh
python3 install.py --vault "$HOME/Obsidian/Main" --client codex-desktop --client claude-cli
```

The package includes `obsidian-write-note` and `obsidian-edit-note` skills. For Claude Desktop, optionally import both ZIP files from `claude-skills/` under **Customize → Skills**.

### Hermes Agent, Kimi Code and Grok Build

Run this command on the computer that has your vault. Keep only the clients you use.

```sh
python3 install.py --vault "$HOME/Obsidian/Main" --client hermes --client kimi-code --client grok-cli
```

Each local integration also installs both note skills in the client's `skills/` directory. Restart the client and ask “List my Obsidian vaults.”

- **[Hermes Agent](https://hermes-agent.nousresearch.com/docs/user-guide/features/mcp)** uses `~/.hermes/config.yaml` under `mcp_servers`. Set `HERMES_HOME` to target a different profile. Fresh setups use JSON syntax, which is valid YAML. To merge an existing non-JSON YAML file, run setup with a Python environment containing PyYAML (`python3 -m pip install PyYAML` in a virtual environment). Keep that environment available because the client uses its Python interpreter to launch the bridge.
- **[Kimi Code](https://moonshotai.github.io/kimi-code/en/customization/mcp)** uses `~/.kimi-code/mcp.json` under `mcpServers`. Set `KIMI_CODE_HOME` to override the directory. For an older [Kimi CLI installation](https://moonshotai.github.io/kimi-cli/en/customization/mcp.html) using `~/.kimi`, run `KIMI_CODE_HOME="$HOME/.kimi" python3 install.py --client kimi-code --vault "$HOME/Obsidian/Main"`. Check the connection with `/mcp`.
- **[Grok Build CLI](https://docs.grok.com/build/overview)** uses `~/.grok/config.toml` under `mcp_servers`. Set `GROK_HOME` to override the directory. Run `grok mcp list` to check registration.

### Grok Bot cloud setup

[Grok Bot runs stdio servers on its cloud computer](https://docs.grok.com/grok-bot/mcp). The server is available to every Bot on your account. Choose a folder you intend to share with those Bots. For a vault that stays on your computer, use Grok Build CLI instead.

1. On the Bot's computer, make sure Python 3.11+, the extracted bridge and the intended vault folder are available. From the bridge directory, run the following command with a path on that computer.

   ```sh
   python3 install.py --client grok-bot --vault "$HOME/Obsidian/Shared"
   ```

2. Register the printed server name and stdio command in Grok Bot's MCP setup. Keep the bridge at the printed location.
3. Ask Grok Bot to list the available vaults and confirm the shared folder is correct.

This option prints registration instructions only. It does not register the server, upload notes or sync a desktop vault.

### Connect another local app

Choose `other` during setup and enter the app or command name. The installer checks known locations and searches for a compatible configuration. To select an app or an existing config directly, use one of these commands.

```sh
python3 install.py --vault "$HOME/Obsidian/Main" --client other --other-app example-cli
python3 install.py --vault "$HOME/Obsidian/Main" --client other --other-config "$HOME/.example/mcp.json"
```

The config must already contain a compatible MCP section, such as `mcpServers` in JSON or JSONC, `servers` in an MCP-specific JSON or JSONC file, or `mcp_servers` in TOML. Run `python3 install.py --help` for all flags and client aliases.

## Tool reference

The four note and folder tools accept an optional `vault` argument. Supply a name or an exact listed path to target one call without switching. Omit it to use the active vault.

| Tool | Arguments | Behavior |
| --- | --- | --- |
| `list_vaults` | None | Returns allowed names and paths, active and default paths, and the creation directory if enabled. |
| `switch_vault` | `vault` | Selects an allowed vault by name or exact path. |
| `create_vault` | `name` | Creates a new direct child with an empty `.obsidian` folder. Requires `--vaults-dir`. Keeps the active vault unchanged. |
| `list_folder` | Optional `path`, `vault` | Lists immediate subfolders and Markdown notes. Omit `path` for the root. |
| `create_folder` | `path`, optional `vault` | Creates a folder and missing parents. |
| `read_note` | `path`, optional `vault` | Returns the Markdown content and its revision. |
| `write_note` | `path`, `content`, optional `expected_revision`, `vault` | Creates a note or replaces its full content after checking the supplied revision. |

### File and editing rules

- Use vault-relative paths with forward slashes, including on Windows. Notes must be UTF-8 `.md` files of at most 1 MiB. Create missing parent folders before writing.
- For a new note, omit `expected_revision`. An existing note is protected from accidental replacement. For edits or appends, read the note first, merge the changes, then write the full content to the same vault and path with the returned revision.
- Hidden path components, `..`, symbolic links, Windows reparse points and hard-linked notes are unsupported. The bridge creates a hidden `.obsidian-notes-mcp.lock` file to coordinate writes.
- The bridge has no dedicated full-text search, delete, rename, move or attachment tools. Assistants can browse folders and read individual notes. Copying Markdown between vaults leaves the source in place and does not copy embedded files.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| The app shows no tools or only the original four | Rerun setup from the updated extracted folder with your desired options. Restart the app or MCP server and check that it launches the updated `server.py`. |
| A vault is missing | Check that it is a direct child of the configured parent and contains `.obsidian`. For a nested vault or custom configuration folder, add its vault root with `--extra-vault`. |
| A vault name is ambiguous | Ask for `list_vaults` and use the exact listed path. |
| Creation is disabled or fails | Check the creation directory with `list_vaults`. Configure a writable `--vaults-dir` and choose a single unused folder name without slashes. |
| A new vault is missing from Obsidian | Choose **Open folder as vault** in Obsidian and select the path returned by the bridge. |
| A note already exists or changed during editing | Read the latest version, merge the intended changes and retry with its revision. |
| The extracted bridge folder moved | Rerun the installer from its new location with the same client and vault options, then restart the app. |

## Build and test

From the repository root, run the tests and rebuild the installer with Python 3.11 or later.

```sh
python3 -m unittest discover -s tests
python3 package.py
python3 -m zipfile -t dist/obsidian-vault-bridge.zip
```

The ZIP includes the installer, MCP server, README, MIT license, both skills and their individual Claude import archives.

## License

Obsidian Vault Bridge is available under the [MIT License](LICENSE).
