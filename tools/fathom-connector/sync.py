#!/usr/bin/env python3
"""Fathom -> Infinite Intake connector.

What it does (ingestion only, no atomization):

1. Reads the API key from the FATHOM_API_KEY environment variable. No key: it prints
   "skipped: no FATHOM_API_KEY" and exits 0, so a scheduled run never fails on a missing key.
2. Pages /meetings (cursor pagination) with transcript, highlights, action items and
   the default summary inlined.
3. Dedups by Fathom recording id against intake/sources/fathom/.
4. Classifies scope deterministically (tools/intake-run/classifier.py, driven by config)
   and writes each NEW meeting to:

     intake/sources/fathom/<scope>/<YYYY-MM-DD>_<slug>/archive/transcript.md
     intake/sources/fathom/<scope>/<YYYY-MM-DD>_<slug>/intake-fathom-<date>-<slug>.md

Processing (signal extraction, knowledge nodes) is a SEPARATE step (atomize.sh).

Usage:
    python3 sync.py --dry-run     # auth + list + classify, write nothing
    python3 sync.py               # real sync

Env:
    FATHOM_API_KEY         required
    FATHOM_LOOKBACK_DAYS   rolling lookback window (default: config fathom.lookback_days, 14)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "intake-run"))
from classifier import scope_of  # noqa: E402
from intake_common import CFG, ROOT, default_scope, namespace_for, scopes  # noqa: E402

RUNTIME_DIR = Path(__file__).resolve().parent
REPO_ROOT = ROOT
INTAKE = REPO_ROOT / "intake" / "sources" / "fathom"
STATE_DIR = RUNTIME_DIR / "state"
LOG_FILE = STATE_DIR / "sync.log"
STATE_FILE = STATE_DIR / "last_run.txt"

API_BASE = "https://api.fathom.ai/external/v1"
LOOKBACK_DAYS = int(os.environ.get("FATHOM_LOOKBACK_DAYS") or CFG["fathom"].get("lookback_days", 14))
MAX_PAGES = 40

KNOWN_SCOPES = set(scopes())


def log(msg: str) -> None:
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def read_api_key() -> str | None:
    key = (os.environ.get("FATHOM_API_KEY") or "").strip()
    if not key:
        log("skipped: no FATHOM_API_KEY (set it in your environment, see SETUP.md)")
        return None
    return key


def slugify(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", (s or "untitled").lower())
    s = re.sub(r"[\s_]+", "-", s).strip("-")
    return (s or "untitled")[:60]


def parse_ts(s: str | None) -> datetime:
    """Fathom returns ISO 8601 with a Z suffix. Fall back to now() rather than crash."""
    if not s:
        return datetime.now(timezone.utc)
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        log(f"WARN: unparseable timestamp {s!r}, using now()")
        return datetime.now(timezone.utc)


def existing_ids() -> set[str]:
    """Every Fathom recording id already captured, so meetings are never re-created."""
    ids: set[str] = set()
    if not INTAKE.exists():
        return ids
    # Dedup on the explicit field only. The share URL carries a DIFFERENT id
    # (url .../calls/812049818 vs recording_id 180288246), so scanning URLs would
    # seed the set with ids that can never match and, worse, could collide with a
    # real recording_id and silently skip a meeting.
    field_re = re.compile(r"^fathom_recording_id:\s*(\S+)\s*$", re.MULTILINE)
    for f in INTAKE.rglob("*.md"):
        if f.parent.name == "archive":
            continue
        try:
            head = f.read_text(errors="replace")[:4000]
        except OSError:
            continue
        m = field_re.search(head)
        if m:
            ids.add(m.group(1).strip().strip('"'))
    return ids


def owner_rid(folder) -> str | None:
    """The fathom_recording_id of the meeting a capture folder already holds."""
    field_re = re.compile(r"^fathom_recording_id:\s*(\S+)\s*$", re.MULTILINE)
    for f in folder.glob("*.md"):
        m = field_re.search(f.read_text(errors="replace")[:4000])
        if m:
            return m.group(1).strip().strip('"')
    return None


class FathomClient:
    def __init__(self, api_key: str):
        self.headers = {"X-Api-Key": api_key, "accept": "application/json"}

    def list_meetings(self, cursor: str | None = None) -> dict:
        params = {
            "include_transcript": "true",
            "include_highlights": "true",
            "include_action_items": "true",
            "include_summary": "true",
        }
        if cursor:
            params["cursor"] = cursor
        req = urllib.request.Request(f"{API_BASE}/meetings?{urllib.parse.urlencode(params)}", headers=self.headers)
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.loads(r.read().decode("utf-8"))


# ---- Normalisation for the shared classifier ---------------------------

def to_classifier_shape(m: dict) -> tuple[dict, dict, dict]:
    """Fathom's meeting shape -> the shape classifier.py expects.

    The classifier holds the tuned domain map and content hints and is shared across
    transports, so the adapter lives here rather than forking the classifier.
    """
    invitees = [{"email": (i.get("email") or "")} for i in (m.get("calendar_invitees") or [])]
    organizer = {"email": ((m.get("recorded_by") or {}).get("email") or "")}
    meeting = {
        "name": m.get("title") or m.get("meeting_title") or "",
        "invitees": invitees,
        "organizer": organizer,
    }
    transcript = {"data": [
        {"speaker": ((seg.get("speaker") or {}).get("display_name") or ""),
         "text": seg.get("text") or ""}
        for seg in (m.get("transcript") or [])
    ]}
    notes = {"markdownContent": ((m.get("default_summary") or {}).get("markdown_formatted") or "")}
    return meeting, transcript, notes


# ---- Rendering ---------------------------------------------------------

def format_transcript(segments: list[dict]) -> str:
    out = []
    for seg in segments:
        speaker = ((seg.get("speaker") or {}).get("display_name") or "Unknown")
        ts = seg.get("timestamp") or ""
        text = (seg.get("text") or "").strip()
        if text:
            out.append(f"**{speaker}** [{ts}]: {text}" if ts else f"**{speaker}**: {text}")
    return "\n\n".join(out)


def fmt_time(v) -> str:
    try:
        t = int(float(v))
    except (TypeError, ValueError):
        return ""
    h, rem = divmod(t, 3600)
    mm, ss = divmod(rem, 60)
    return f"{h:02d}:{mm:02d}:{ss:02d}" if h else f"{mm:02d}:{ss:02d}"


def render_transcript_md(m: dict) -> str:
    """Raw capture. Lives under archive/, validator-exempt. Never edited."""
    title = m.get("title") or m.get("meeting_title") or "(untitled)"
    body = [f"# {title}", "",
            f"<!-- raw Fathom capture. fathom_recording_id={m.get('recording_id')} "
            f"url={m.get('url', '')} -->", ""]

    highlights = m.get("highlights") or []
    if highlights:
        body += ["## Highlights (operator-marked)", ""]
        for h in highlights:
            ts = fmt_time(h.get("start_time"))
            kind = h.get("type") or "Highlight"
            summary = (h.get("summary") or "").strip()
            text = (h.get("text") or "").strip()
            line = f"- **{kind}**" + (f" [{ts}]" if ts else "") + (f": {summary}" if summary else "")
            body.append(line)
            if text and text != summary:
                body.append(f"  > {text}")
        body.append("")

    actions = m.get("action_items") or []
    if actions:
        body += ["## Action Items (Fathom-generated)", ""]
        for a in actions:
            who = (a.get("assignee") or {}).get("name") or ""
            ts = a.get("recording_timestamp") or ""
            done = "x" if a.get("completed") else " "
            desc = (a.get("description") or "").strip()
            suffix = " ".join(p for p in (f"({who})" if who else "", f"[{ts}]" if ts else "") if p)
            body.append(f"- [{done}] {desc} {suffix}".rstrip())
        body.append("")

    summary = ((m.get("default_summary") or {}).get("markdown_formatted") or "").strip()
    if summary:
        body += ["## AI Summary (Fathom-generated)", "", summary, ""]

    segments = m.get("transcript") or []
    if segments:
        body += ["## Full Transcript", "", format_transcript(segments), ""]

    return "\n".join(body) + "\n"


def iso_z(ts) -> str:
    """Fathom timestamp -> ISO UTC with Z, or empty when missing."""
    if not ts:
        return ""
    return parse_ts(ts).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def render_intake_stub(m: dict, scope: str, slug: str, date_str: str,
                       conf: float, reason: str) -> str:
    record_id = f"intake-fathom-{date_str}-{slug}"
    invitees = [i.get("email", "") for i in (m.get("calendar_invitees") or []) if i.get("email")]
    recorder = (m.get("recorded_by") or {}).get("email", "")
    url = m.get("url") or f"https://fathom.video/calls/{m.get('recording_id')}"
    title = m.get("title") or m.get("meeting_title") or "(untitled)"
    domains_type = m.get("calendar_invitees_domains_type") or "unknown"
    n_high = len(m.get("highlights") or [])
    n_act = len(m.get("action_items") or [])

    fm = [
        "---",
        f'id: "{record_id}"',
        f'aliases: ["{record_id}"]',
        'type: "intake-record"',
        f'namespace: "{namespace_for(scope)}"',
        'source: "fathom"',
        f"creator: {json.dumps(recorder or 'unknown')}",
        f"original_ref: {json.dumps(url)}",
        f"fathom_recording_id: {m.get('recording_id')}",
        f'received_at: "{datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")}"',
        # Recording window, so a Wispr capture of the same call can be matched by overlap
        # (tools/live-transcript/wispr_bridge.py resolve).
        f'window_start: "{iso_z(m.get("recording_start_time"))}"',
        f'window_end: "{iso_z(m.get("recording_end_time"))}"',
        'raw_capture: "./archive/transcript.md"',
        f"summary: {json.dumps(f'Fathom meeting captured by the connector: {title}. Needs processing before it becomes knowledge.')}",
        f"why_it_matters: {json.dumps('Auto-captured meeting awaiting signal extraction and routing. Not yet triaged.')}",
        'lifecycle_state: "scratch"',
        "confidence: 0.6",
        'retrieval_class: "ephemeral"',
        'export_class: "internal"',
        f'created: "{date_str}"',
        "---",
        "",
        f"# {title}",
        "",
        "## Source",
        "",
        "- Platform: Fathom",
        f"- Scope (connector-classified): {scope} (confidence {conf:.2f})",
        f"- Classification reason: {reason}",
        f"- Attendee domains: {domains_type}",
        f"- Original: {url}",
        f"- Recorded by: {recorder or 'unknown'}",
        f"- Attendees: {', '.join(invitees) if invitees else 'unknown'}",
        f"- Operator highlights: {n_high} | Action items: {n_act}",
        "- Raw capture: ./archive/transcript.md",
        "",
        "## Status",
        "",
        "Auto-captured by the Fathom connector. Not yet processed.",
        "Run the intake processing step (tools/fathom-connector/atomize.sh) to write the digest.",
        "",
    ]
    return "\n".join(fm)


# ---- State -------------------------------------------------------------

def save_last_run(t: datetime) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(t.isoformat())


# ---- Main --------------------------------------------------------------

def run(dry_run: bool) -> int:
    key = read_api_key()
    if not key:
        return 0
    client = FathomClient(key)
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)
    mode = "DRY-RUN" if dry_run else "SYNC"
    log(f"[{mode}] polling Fathom for meetings since {cutoff.date()} "
        f"(lookback {LOOKBACK_DAYS}d)")

    seen = existing_ids()
    log(f"already captured: {len(seen)} meeting(s) in {INTAKE.relative_to(REPO_ROOT)}")

    cursor, page = None, 0
    total = new = already = old = 0

    while page < MAX_PAGES:
        page += 1
        try:
            data = client.list_meetings(cursor)
        except urllib.error.HTTPError as e:
            log(f"ERROR listing meetings (page {page}): HTTP {e.code} {e.reason}")
            return 1
        except (urllib.error.URLError, OSError, ValueError) as e:
            log(f"ERROR listing meetings (page {page}): {e}")
            return 1

        items = data.get("items") or []
        if not items:
            break

        for m in items:
            total += 1
            rid = str(m.get("recording_id"))
            started = parse_ts(m.get("recording_start_time") or m.get("created_at"))
            if started < cutoff:
                old += 1
                continue
            if rid in seen:
                already += 1
                continue

            date_str = started.strftime("%Y-%m-%d")
            title = m.get("title") or m.get("meeting_title") or "untitled"
            slug = slugify(title)

            cm, ct, cn = to_classifier_shape(m)
            scope, conf, reason = scope_of(cm, ct, cn)
            if scope not in KNOWN_SCOPES:
                scope = default_scope()

            # Two meetings on the same day can carry the same Fathom title
            # (for example "Quick sync"), which collides on the folder
            # name and silently overwrote the earlier call's transcript. Suffix the
            # recording id when the existing folder belongs to a different meeting.
            dirname = f"{date_str}_{slug}"
            probe = INTAKE / scope / dirname
            if probe.exists() and owner_rid(probe) not in (None, rid):
                dirname = f"{date_str}_{slug}-{rid}"

            rel = f"intake/sources/fathom/{scope}/{dirname}/"
            new += 1

            if dry_run:
                log(f"WOULD WRITE: {rel} (scope={scope}, conf={conf:.2f}, "
                    f"segments={len(m.get('transcript') or [])}, "
                    f"highlights={len(m.get('highlights') or [])})")
                continue

            out = INTAKE / scope / dirname
            (out / "archive").mkdir(parents=True, exist_ok=True)
            (out / "archive" / "transcript.md").write_text(render_transcript_md(m))
            stub = out / f"intake-fathom-{date_str}-{slug}.md"
            stub_slug = slug
            if dirname.endswith(f"-{rid}"):
                # The stub's id must be unique too, not only the folder: two stubs
                # sharing one id make every edge from their nodes ambiguous.
                stub_slug = f"{slug}-{rid}"
                stub = out / f"intake-fathom-{date_str}-{stub_slug}.md"
            if not stub.exists():
                stub.write_text(render_intake_stub(m, scope, stub_slug, date_str, conf, reason))
            seen.add(rid)
            log(f"WROTE: {rel} (scope={scope}, conf={conf:.2f})")

        cursor = data.get("next_cursor")
        if not cursor:
            break

    if not dry_run:
        save_last_run(datetime.now(timezone.utc))

    log(f"Done [{mode}]. seen={total} new={new} already_captured={already} "
        f"outside_window={old}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Fathom -> Infinite Brain OS intake connector")
    ap.add_argument("--dry-run", action="store_true",
                    help="Authenticate, list and classify without writing into the intake.")
    return run(dry_run=ap.parse_args().dry_run)


if __name__ == "__main__":
    sys.exit(main())
