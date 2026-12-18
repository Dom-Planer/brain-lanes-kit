# Setup checklist (in this order)

Tick each one. Each guide says what you do yourself and what your agent does.
First, the day before: `docs/BEFORE-THE-SETUP.md` (developer tools, Sonnet, zip by email).

| # | What | Guide | Minutes |
|---|---|---|---|
| 1 | Lanes (done by /setup-lanes) | lanes/README.md | done |
| 2 | Handy: free offline dictation | docs/handy-setup.md | 10 |
| 3 | 1Password: secrets agents can use without seeing them | docs/setup-1password.md | 20 |
| 4 | Gmail, read only plus drafts | docs/setup-gmail.md | 5 |
| 5 | Context bar and Brief reply style | extras/context-band, extras/output-styles | 5 |
| 6 | First prompts for each lane | docs/first-prompts.md | 5 |
| 7 | Backup, before agents run without asking | docs/setup-backup.md | 15 |

## What the kit already gives you (nothing to install)
- `/setup-lanes`: the one-time interview that creates your lanes.
- `/lane`: the daily board for a lane. Open the lane session and type `/lane`.
- `/pre-compact`: run it before a long chat is compacted. It saves the board and state and gives you a starter
  prompt to paste after `/compact`.
- `/sync`: saves your work, pulls Dom's kit updates, refreshes commands, validates and pushes to your own repo. Run it weekly.
- `/storage`: read-only disk audit when space runs low. It finds what is wasteful and what to move or clear; it never deletes.
- `/negativa` and `/first-principles`: two thinking tools. Before you build or buy something, `/negativa` asks what you can remove or skip instead. `/first-principles` rebuilds a plan from real numbers.
- Commit guard: `/sync` switches it on. It blocks any commit that contains an API key, token, private key or a password export.
- `/save-secret`: how a key or token gets into the Keychain (or 1Password) without an agent seeing it.
  Helper: `extras/secrets/kc.sh`.

## Optional extras (copy once, then restart the Claude app)
```bash
mkdir -p ~/.claude/mods ~/.claude/output-styles
cp -R ~/brain/extras/context-band ~/.claude/mods/
cp ~/brain/extras/output-styles/brief.md ~/.claude/output-styles/
```
The context bar also needs two lines in `~/.claude/settings.json` (see `extras/context-band/README.md`): without them the app does not load it.
- Context bar: a coloured strip above the message box ("Context 384k / 1M, 38%"). When it turns yellow, run
  `/pre-compact` before the chat gets too long.
- Brief style: pick "Brief" as the output style so agents answer in 1 to 3 lines.

## Daily habit
Open each lane, type `/lane`, read what needs you. Before a lane chat gets long: `/pre-compact`, `/compact`,
paste the starter. Run `/sync` weekly to get Dom's updates.
