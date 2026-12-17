---
id: "cmd-sync"
aliases: ["cmd-sync", "sync"]
type: "Command"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Command that saves the brain to the operator's own repo and pulls the latest kit updates from upstream, without overwriting the operator's own files."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
description: "Save my work, pull Dom's latest kit (upstream), refresh the command copies, validate, push to my own repo, report what changed."
created: "2026-12-11"
---

# /sync

Run it now and then (weekly is fine) and whenever Dom says there is an update. Two remotes: `origin` is the
operator's own private repo (read and write), `upstream` is Dom's kit (read only, push is disabled).

## Steps
1. `git remote -v`: origin must be the operator's own repo, upstream the kit with push DISABLED. If not,
   stop and say what is wrong.
   Then check the commit guard is on: `git config core.hooksPath` must print `extras/git-hooks`. If it prints
   nothing, switch it on with `git config core.hooksPath extras/git-hooks` and tell the operator. The guard
   blocks a commit that contains an API key, token, private key or a password export. If it ever blocks a
   commit, follow the steps it prints. Never bypass it (no `--no-verify`) and never switch it off.
2. **Save first.** `git status --porcelain`. If there are changes: look at the file names. If any looks like a
   secret (.env, *token*, *key*, *.pem, credentials*, a CSV of customer data), stop and ask. Otherwise commit
   them: `sync: save work <date>`.
3. **See what is new.** `git fetch upstream`, then `git log --oneline HEAD..upstream/main`. Nothing new: say
   "up to date", push origin, and stop.
4. **Pull.** `git pull --no-rebase upstream main`. If there is a conflict: stop, list the files, explain each
   side in one line, and ask. Never resolve a conflict by throwing away the operator's version of anything under
   `lanes/`, `CLAUDE.md` or `AGENTS.md`. Never use `--force`, `reset --hard` or `checkout --` to "fix" it.
5. **Refresh copies.** `bash sync-adapters.sh` then `bash _system/validate.sh`. Report errors; do not hide them.
   Commit any regenerated files: `sync: refresh adapters`.
6. **Push to my own repo.** `git push origin main`. Never push to upstream.
7. **Report in a few lines:** the titles of the new upstream commits, whether any command or extra changed
   (if `entities/commands/` changed: restart the Claude app; if `extras/` changed: say which and offer to
   copy it again per docs/SETUP-CHECKLIST.md), and the push result.

## Never
Delete a file, force-push, push to upstream, or print a secret.
