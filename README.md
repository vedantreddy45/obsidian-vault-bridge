# Obsidian Vault Bridge

Ask your AI app to create folders, write Markdown notes, and edit notes in your Obsidian vault. Connect several apps to the same vault to work with the same notes from each one.

Works with Codex, Claude Desktop, Claude Code, Gemini CLI, GitHub Copilot, and OpenCode.

## Get started

1. Install Python 3.11 or later if you need it.
2. [Download the installer ZIP](https://github.com/vedantreddy45/obsidian-vault-bridge/blob/main/dist/obsidian-vault-bridge.zip) and extract it to a folder you’ll keep.
3. Quit the AI app you want to connect. Open a terminal in the extracted folder and run `python3 install.py` on macOS or Linux, or `py -3 install.py` on Windows.
4. Choose a vault. For an **existing vault**, enter its folder path. You can choose a subfolder if that’s all you want the AI to access. For a **new vault**, enter a path for the installer to create, then open it in Obsidian with **Open folder as vault**.
5. Choose one or more apps from the installer’s list. Reopen your app when setup finishes.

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
