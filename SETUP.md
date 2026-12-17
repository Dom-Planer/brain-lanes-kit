---
id: "setup-infinite-intake"
aliases: ["setup-infinite-intake", "setup"]
type: "Doc"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "How to set up and schedule Infinite Intake: prerequisites, environment variables, running it, verifying it."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
created: "2026-10-16"
---

> Optional and technical. Skip this file during setup; your lanes do not need it.


# Setup: Infinite Intake

Infinite Intake pulls meeting transcripts, email and live call transcripts into this brain
and writes a short digest of each into `knowledge/<namespace>/comms/`. Everything runs on
your machine. Nothing is pushed or sent anywhere.

Every source is optional. A source you have not set up prints `skipped: ...` and the run
carries on.

## Prerequisites

- Claude Code (`claude` on your PATH). Needed to write digests. Without it captures still
  land, they are just not digested.
- python3 (3.9 or newer). No packages to install.
- Fathom, optional: an API key (Fathom, Settings, API access).
- Email, optional: the Google Workspace CLI (`gws`), signed in read-only to the mailbox.
- Wispr Flow, optional: the macOS app with its meeting Notetaker on. No bot joins your calls.

## 1. Config

```bash
cd tools/intake-run
cp config.example.json config.json
cp glossary.example.txt glossary.txt     # optional: fixes names the transcriber mangles
```

Edit `config.json`:

- `operator`: your name, your own email addresses and domains.
- `scopes`: one entry per bucket (the example has `work` and `personal`). Add the email
  domains and keywords that belong to each. `namespace` is the folder under `knowledge/`
  where that scope's digests go; the default `personal-operator` already exists.
- `email.gws_config_dirs`: one `gws` sign-in directory per mailbox.
- `calendar.gws_config_dirs`: optional, lets a Wispr call be matched to its calendar event.

`config.json`, `glossary.txt` and every `state/` folder are gitignored.

## 2. Environment variables

| Variable | Needed for | Notes |
|---|---|---|
| `FATHOM_API_KEY` | Fathom | Without it: `skipped: no FATHOM_API_KEY` |
| `BRAIN_ROOT` | any | Default is this repo; set only to run from elsewhere |
| `INTAKE_CONFIG` | any | Default is `tools/intake-run/config.json` |
| `WISPR_MEETINGS_DIR` | Wispr | Default is the macOS Wispr Flow meetings folder |

Put the key in your shell profile or load it from your password manager at run time. Never
write it into a file in this repo. For a scheduled run, set it in the launchd plist
(`EnvironmentVariables`) or have the job's wrapper export it.

Email sign-in: follow the `gws` CLI's own login, once per mailbox, into the directory you
listed in `email.gws_config_dirs` (the CLI reads that directory from
`GOOGLE_WORKSPACE_CLI_CONFIG_DIR`). Use read-only scopes.

## 3. Check it, then run it

```bash
bash tools/intake-run/intake-run.sh --dry-run    # checks every source, writes nothing, calls no model
bash tools/intake-run/intake-run.sh --now        # real run, no waiting for quiet threads or Wispr holds
```

Useful flags: `--now --expect-fathom` (Fathom was on the call, so Wispr waits for it),
`--scope <scope>` (label the newest Wispr call), `--only-scope <scope>` (digest one scope).

## 4. Schedule it (macOS launchd)

Save as `~/Library/LaunchAgents/local.intake-run.plist`, replace the placeholder paths, then
`launchctl load ~/Library/LaunchAgents/local.intake-run.plist`. It runs every 4 hours.
Keep logs outside Documents (macOS blocks background jobs from writing there).

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>local.intake-run</string>
  <key>ProgramArguments</key><array>
    <string>/bin/bash</string>
    <string>/PATH/TO/YOUR/BRAIN/tools/intake-run/intake-run.sh</string>
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    <key>FATHOM_API_KEY</key><string>SET-ME</string>
  </dict>
  <key>StartInterval</key><integer>14400</integer>
  <key>StandardOutPath</key><string>/Users/YOU/Library/Logs/intake-run.log</string>
  <key>StandardErrorPath</key><string>/Users/YOU/Library/Logs/intake-run.log</string>
</dict></plist>
```

If your brain lives under Documents or iCloud, macOS may block background access. Move the
brain, or grant Full Disk Access to `/bin/bash`.

## 5. Optional: the session scribe

The scribe writes a ledger entry for every Claude Code session in this brain. The scheduled
run already sweeps recent sessions. For near real time, add a Stop hook to
`.claude/settings.local.json` (not the shared settings):

```json
{ "hooks": { "Stop": [ { "hooks": [ { "type": "command",
  "command": "python3 \"$CLAUDE_PROJECT_DIR/tools/session-scribe/scribe.py\" --hook" } ] } ] } }
```

## Verify it worked

1. `bash tools/intake-run/intake-run.sh --dry-run` ends with `done` and shows `skipped:` only
   for sources you have not set up.
2. After a real run, `intake/sources/fathom/<scope>/` (or `email/`, `live/`) holds one folder
   per capture, each with an `intake-*.md` stub and `archive/transcript.md`.
3. A digested stub has `atomized: true` and a `digest:` path. Open that file under
   `knowledge/<namespace>/comms/`.
4. `python3 tools/intake-run/health.py status` lists each source that has run and when it
   last succeeded. A source with no success for 24 hours raises a notification.
5. `tail ~/Library/Logs/intake-run.log` for the scheduled run; `git log --oneline` shows an
   `intake-run:` commit for each run that wrote files.
6. `bash _system/validate.sh` still ends with `All checks passed`.

## Where things are

| Path | What |
|---|---|
| `tools/intake-run/` | orchestrator, config, health, weekly quality check, shared helpers |
| `tools/fathom-connector/` | Fathom sync, glossary annotator, the atomizer (all sources) |
| `tools/email-connector/` | read-only email sync |
| `tools/live-transcript/` | Wispr Flow bridge and live reader |
| `tools/session-scribe/` | session ledger writer and exporter |
| `intake/sources/` | raw captures |
| `knowledge/<namespace>/comms/` | digests |

A digest the atomizer cannot decide on is listed in
`tools/fathom-connector/state/needs-human.txt`. Resolve it, then delete its line.
