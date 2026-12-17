---
id: "cmd-storage"
aliases: ["cmd-storage", "storage"]
type: "Command"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Command that audits disk space read-only, finds what is wasteful, and proposes safe ways to free space without deleting anything itself."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
description: "Read-only disk audit: biggest folders, caches, old downloads, trash, developer leftovers, agent logs. Reports sizes and recommends; the operator decides and does any clearing."
created: "2026-12-11"
---

# /storage

Run it when macOS warns about low disk space or about once a month. Agents fill disks: session transcripts,
downloaded models, caches, screenshots. This command finds where the space went. **It never deletes.**

Cost: it is mechanical shell work. Use ONE Haiku 5.5 agent (or do it yourself) and keep output short.

## 1. The numbers (and why two screens disagree)
- `df -h /` and `diskutil info / | grep -i -E 'free|available|purgeable'`.
- macOS shows two figures: space free now, and space free "if purgeable files were cleared" (caches,
  iCloud-optimised files). A low-space warning can use the smaller one. Report both and say which is which.
- `tmutil listlocalsnapshots /` (local Time Machine snapshots can hold tens of GB). Report only.

## 2. Where it went (read only, depth-limited, never crossing into other users' folders)
- `du -hd 1 ~ 2>/dev/null | sort -hr | head -15`, then drill into the top three with the same command.
- Known space hogs, size each: `~/Downloads`, `~/.Trash`, `~/Library/Caches`, `~/Library/Developer`,
  `~/Library/Application Support` (top 10 folders), `~/Library/Containers`, `~/Library/Messages`,
  `~/Library/Application Support/MobileSync` (iPhone backups), `~/Movies`, `~/Pictures` (Photos library),
  `~/.claude` and `~/.codex` (transcripts, caches), model folders (Handy, Ollama, Hugging Face), Docker data.
- Developer leftovers: `find ~ -name node_modules -maxdepth 5 -type d -prune`, old virtual environments
  (`.venv`, `venv`), build folders. Size them; do not enter them.
- Single big files: `find ~ -type f -size +500M 2>/dev/null` (skip `~/Library` internals), newest first.
- Old downloads: files in `~/Downloads` older than 90 days, grouped by type (dmg, zip, pdf, png, csv), with sizes.

## 3. Report (short)
First line: free now, free with purgeable, and the single biggest cause. Then a table: where, size, what it is,
how it can be freed, risk (safe, check first, keep). Group into:
- **Safe wins:** installers (.dmg, .zip already unpacked), emptied-app caches, old screenshots, Trash.
- **Check first:** large files only the operator can judge (videos, exports, customer data), old project folders.
- **Keep:** anything an agent, lane, backup or app currently uses.
Say how much each group frees and the total.

## 4. How space gets freed (the operator does it)
Never delete from this command. Offer, in order of safety: (1) the operator empties Trash and uses
Apple menu > System Settings > General > Storage recommendations; (2) move big files to an external drive or
iCloud Drive; (3) move old items to `~/Archive-<date>/` (a move, reversible) and list what moved; (4) only the
operator deletes, after seeing the list. Credit card exports, password CSVs and invoices are never "waste":
flag them and keep them.

## Never
Delete, empty, uninstall or clean anything. Open or print file contents. Touch another lane's folders.
