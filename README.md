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

- Codex Desktop, CLI, and IDE extension (`codex`)
- Claude Desktop (`claude`)
- Claude Code (`claude-code`)
- Gemini CLI (`gemini`)
- GitHub Copilot CLI and VS Code (`copilot`)
- OpenCode desktop and terminal (`opencode`)
