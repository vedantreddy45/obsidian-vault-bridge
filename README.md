# Obsidian Vault Bridge

## Install

1. Make sure you have Python 3.11 or later.
2. [Download the ZIP](https://github.com/vedantreddy45/obsidian-vault-bridge/blob/main/dist/obsidian-vault-bridge.zip) and extract it.
3. Close the AI apps you want to set up. Open a terminal in the extracted folder and run `python3 install.py` on macOS or Linux, or `py -3 install.py` on Windows.
4. Choose a vault as described below, then enter the setup name for each app you want to connect. Separate multiple names with spaces.
5. Reopen your AI apps after setup finishes.

## Set up your Obsidian vault

- **Use an existing vault.** Choose `e` and enter the path to your vault folder. You can also enter a subfolder to give the AI access to just that part of the vault.
- **Create a new vault.** Choose `n` and enter the path where you want the new folder. Then open Obsidian, choose **Open folder as vault**, and select the folder the installer created.

## Supported AI apps

- ChatGPT Desktop in Codex mode (`chatgpt-desktop`)
- Codex Desktop (`codex-desktop`)
- Codex CLI (`codex-cli`)
- Codex IDE extension (`codex-ide-extension`)
- Claude Desktop (`claude-desktop`)
- Claude Code CLI (`claude-cli`)
- Gemini CLI (`gemini-cli`)
- GitHub Copilot CLI (`copilot-cli`)
- GitHub Copilot in VS Code (`copilot-vscode`)
- OpenCode Desktop (`opencode-desktop`)
- OpenCode CLI (`opencode-cli`)
- Grok CLI (choose `other`, then enter `grok`)

For another local app, choose `other` and enter its command name. Setup looks for a compatible MCP file. To supply the path yourself, add `--client other --other-config "/path/to/mcp.json"` to the setup command.
