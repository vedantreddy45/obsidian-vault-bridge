# Obsidian Vault Bridge

Ask your AI app to create folders, write Markdown notes, and edit notes in your Obsidian vault. Connect several apps to the same vault to work with the same notes from each one.

## Get started

1. Install Python 3.11 or later if you need it.
2. [Download the installer ZIP](https://github.com/vedantreddy45/obsidian-vault-bridge/blob/main/dist/obsidian-vault-bridge.zip) and extract it to a folder you’ll keep.
3. Quit the AI app you want to connect. Open a terminal in the extracted folder and run the setup command for your computer.

   | Your computer | Setup command |
   | --- | --- |
   | macOS or Linux | `python3 install.py` |
   | Windows | `py -3 install.py` |

4. Choose a vault. For an **existing vault**, enter its folder path. You can choose a subfolder if that’s all you want the AI to access. For a **new vault**, enter a path for the installer to create, then open it in Obsidian with **Open folder as vault**.
5. Enter the name of your app from the table below. You can enter several names separated by spaces. Reopen your app when setup finishes.

## Pick the app you use

| Your app | Enter in setup | Where to look for `obsidian-notes` |
| --- | --- | --- |
| Codex Desktop, ChatGPT desktop in **Codex** mode, Codex CLI, or the Codex IDE extension | `codex` | In a local Codex chat, type `/mcp`. In a terminal, run `codex mcp list` if you use the CLI. |
| Claude Desktop | `claude` | Open **Connectors** in Claude Desktop. |
| Claude Code | `claude-code` | Type `/mcp` in a local session. |
| Gemini CLI | `gemini` | Type `/mcp` in a trusted local project. |
| GitHub Copilot CLI or the Copilot harness in VS Code | `copilot` | Type `/mcp` in the CLI or check MCP servers in VS Code. |
| OpenCode desktop or terminal | `opencode` | Open a local project. Check **Extensions** in the desktop app or run `opencode mcp list` from the project folder. |

If you use the installed ChatGPT app, switch to **Codex** before starting a local chat. [ChatGPT desktop MCP guide](https://learn.chatgpt.com/docs/extend/mcp)

## Write your first note

Try this in your AI app.

> Use the Obsidian tools to create a folder called `MCP Demo`, write a note called `First Note.md` inside it with a short checklist, then read it back to me.

Open `MCP Demo/First Note.md` in Obsidian to see the result. To test edits, ask the AI to add one more item to the checklist.

The package includes two optional skills. **`obsidian-write-note`** helps the AI follow your vault’s conventions when creating a note. **`obsidian-edit-note`** helps it preserve links and unrelated content when making an edit. In Claude Desktop, import the ZIP files from `claude-skills/` under **Customize → Skills** if your account supports custom skill imports.

## Where your notes go

The notes server runs on your computer, and the vault stays there. If your AI app uses a cloud model, the provider can receive note text the model reads. Choose a specific vault subfolder during setup if you only want to give the AI access to those notes.

## Build the ZIP from source

Run `python3 package.py` to build `dist/obsidian-vault-bridge.zip`.
