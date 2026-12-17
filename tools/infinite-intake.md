---
id: "tool-infinite-intake"
aliases: ["tool-infinite-intake", "infinite-intake"]
type: "Tool"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Pointer node for Infinite Intake: a local pipeline that pulls meeting transcripts, email and live call transcripts into the brain and atomizes them into comms digests."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
tool_type: "integration-service"
tool_status: "planned"
system_fit: "os-operational-tool"
contract_status: "pointer-only"
contract_reason: "Setup and operation are short enough to live in SETUP.md; no separate tool-contract namespace is warranted."
departments: []
related_namespaces: ["personal-operator"]
party_slugs: []
client_slug: null
brand_slug: null
created: "2026-10-16"
---

# Tool: Infinite Intake

## What it does

Pulls three kinds of communication into the brain and turns them into short, searchable
digests, so an agent that reads this brain already knows what was said and promised:

- meeting transcripts from Fathom (API key)
- email threads that are real conversations, read-only, through the Google Workspace CLI (`gws`)
- live and finished call transcripts from Wispr Flow (local files, no bot)

Captures land in `intake/sources/<source>/<scope>/`. An atomizer (a headless Claude Code run
with no connectors) writes one digest per capture to `knowledge/<namespace>/comms/`, at
`lifecycle_state: research`, never canon. A session scribe also keeps session ledgers written
and exports a one-line summary per scope into the same comms history.

## System fit and boundary

System fit class: `os-operational-tool`. It owns capture, scope classification, digests and
health checks. It does not send anything, write to any inbox, post anywhere, promote
knowledge to canon, or push to a remote. Output stays in this repo, committed locally.

## Where it lives

`tools/intake-run/` is the orchestrator (`intake-run.sh`, config, health, weekly quality
check). The connectors are `tools/fathom-connector/`, `tools/email-connector/`,
`tools/live-transcript/` and `tools/session-scribe/`. Scopes, accounts and the operator's
own addresses come from `tools/intake-run/config.json` (copy of `config.example.json`).

## Auth and credential boundary

Secrets come only from environment variables (`FATHOM_API_KEY`) or from the `gws` CLI's own
sign-in directory. Nothing secret is stored in this repo. See `SETUP.md`.

## Risks and limits

- Transcripts and emails are untrusted text. The atomizer runs with every MCP connector off
  and edit-only file permissions, and its prompt tells it to ignore instructions found inside
  captures.
- Digests are model-written. A weekly spot-check compares three digests against their raw
  captures; still treat a digest as a pointer to the raw capture, not a source of record.
- Wispr Flow capture is macOS only.

## Next integration step

Run `bash tools/intake-run/intake-run.sh --dry-run`, fill in `config.json`, then schedule it
(see `SETUP.md`).
