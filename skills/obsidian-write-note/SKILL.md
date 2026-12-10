---
name: obsidian-write-note
description: Create Markdown notes in a configured Obsidian vault. Use when the user asks to capture ideas, meeting notes, research, or decisions in Obsidian.
---

# Write a note in Obsidian

Use the `obsidian-notes` MCP tools. When the user names a folder, use it. Otherwise, list the vault or the relevant parent folder and follow the existing organization. Create a new folder only when the request calls for one. Use vault-relative `.md` paths with forward slashes.

Match the vault's existing conventions for names, frontmatter, and internal links when you have an example. A short note can be plain Markdown. For meeting notes, separate decisions from action items and include owners or dates only when the source gives them. Use `[[Wikilinks]]` for notes you can identify, with the path where names are ambiguous.

Create the note with `write_note`, omitting `expected_revision`. If the path already exists, inspect it and apply the user's intent before choosing a new name or editing it. After success, report the vault-relative path.
