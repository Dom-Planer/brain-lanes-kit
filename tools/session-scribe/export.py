#!/usr/bin/env python3
"""Ledger -> scope history. Deterministic, no model.

Reads the scribe entries in session ledgers (sessions/active and sessions/closed), takes each
entry's "Scopes:" lines, and appends them to an agent-sourced comms note per scope, per
session, per day: knowledge/<ns>/comms/<date>-agent-<ledger-slug>.md (comm_source: agent).
Agents then see agent work next to calls and email. Each entry is exported once.
"""
from __future__ import annotations

import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "intake-run"))
from intake_common import ROOT, namespace_for, operator, scopes  # noqa: E402

REPO = ROOT
STATE = HERE / "state" / "exported.json"
NS = {slug: namespace_for(slug) for slug in scopes()}
OP_NAME = (operator().get("name") or "operator").lower()
ENTRY = re.compile(r"### (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) \((\w+)\)\n<!-- scribe:([^ ]+) -->\n(.*?)(?=\n### |\Z)", re.S)


def main():
    done = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    wrote = 0
    for ledger in sorted(list((REPO / "sessions" / "active").glob("*.md")) + list((REPO / "sessions" / "closed").glob("*.md"))):
        text = ledger.read_text(errors="replace")
        if "<!-- scribe:" not in text:
            continue
        for date, hhmm, kind, mark, body in ENTRY.findall(text):
            if mark in done:
                continue
            clients = re.search(r"^Scopes:\s*\n((?:\s*- .*\n?)+)", body, re.M)
            worked = (re.search(r"^Worked on:\s*(.*)$", body, re.M) or [None, ""])[1]
            for m in re.finditer(r"^\s*- ([a-z-]+):\s*(.+)$", clients.group(1) if clients else "", re.M):
                slug, line = m.group(1), m.group(2).strip()
                if slug not in NS or not line or line.lower() == "none":
                    continue
                ns = NS[slug]
                note = REPO / "knowledge" / ns / "comms" / f"{date}-agent-{ledger.stem[11:][:60] or ledger.stem}.md"
                note.parent.mkdir(parents=True, exist_ok=True)
                if not note.exists():
                    nid = f"comms-{ns}-{note.stem}"
                    note.write_text("\n".join([
                        "---", f'id: "{nid}"', f'aliases: ["{nid}"]', 'type: "Knowledge"', f'namespace: "{ns}"',
                        'lifecycle_state: "research"',
                        f'summary: "Agent work in scope {slug} on {date}, from session ledger {ledger.stem}."',
                        "confidence: 0.75", 'retrieval_class: "domain"', 'export_class: "internal"',
                        f'created: "{date}"', 'comm_source: "agent"', f'comm_date: "{date}"',
                        f'scope: "{slug}"', f'people: ["{OP_NAME}"]', "projects: []", f'raw_capture: "sessions/{ledger.parent.name}/{ledger.name}"',
                        "---", "", f"# Agent work, {date}: {ledger.stem[11:]}", "",
                        f"Source: session ledger `sessions/{ledger.parent.name}/{ledger.name}` (auto-written by the session scribe).",
                        "", "## Entries", ""]) + "\n")
                with note.open("a") as f:
                    f.write(f"- {hhmm} ({kind}) {line}" + (f" [session: {worked[:120]}]" if worked else "") + "\n")
                wrote += 1
            done.add(mark)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(sorted(done), indent=1))
    print(f"exported {wrote} scope line(s)")


if __name__ == "__main__":
    main()
