# Context band (optional, Claude desktop app)

A thin coloured bar above the message box: "Context 384k / 1M · 38%". It turns yellow and then red as your
chat nears the point where you should run `/pre-compact`, then `/compact`.

## Install (two steps, and a restart)

1. Copy the folder:
```bash
mkdir -p ~/.claude/mods && cp -R ~/brain/extras/context-band ~/.claude/mods/
```
2. Tell Claude to load it. Copying is not enough: the app only loads a local mod that is named in the
   `env` block of `~/.claude/settings.json`. Add these two lines inside `"env": { ... }` (create the block if
   it is missing, keep the file valid JSON, back it up first):
```json
"CLAUDE_CODE_PLUGIN_DIRS": "~/.claude/mods/context-band",
"CLAUDE_CODE_PLUGIN_DIR_WATCH": "1"
```
3. Quit the Claude app (Cmd+Q) and reopen it. A bar should show above the message box in any session.
   Type `/context-band` to hide or show it.

If you already have other mods, list them all in `CLAUDE_CODE_PLUGIN_DIRS`, separated by commas.

## Choosing when it turns yellow
The colours are measured against one number, `COMPACT_AT`, at the top of `hooks/register.tsx` (default
400,000 tokens). Green below 50% of it, yellow from 70%, red from 90%. The text still shows the real model
window (for example "250k / 1M"). Want to work longer before compacting? Change it to 700000 and restart the app.
A bigger number means longer chats, which cost more of your weekly limit on every message.

Claude desktop only; Codex has no equivalent. Nothing leaves your machine.
