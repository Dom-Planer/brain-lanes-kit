#!/usr/bin/env python3
"""Wispr Flow -> brain bridge: finished (and live) Wispr Flow calls become intake captures.

    wispr_bridge.py read [--minutes N] [--brief]     # the call so far, labelled
    wispr_bridge.py status                           # which meeting, recording or not
    wispr_bridge.py file [--id ID] [--scope S]       # file finished calls as live intake stubs
    wispr_bridge.py resolve [--now] [--expect-fathom] # Fathom wins: cover or release held stubs

Fathom beats Wispr: every finished Wispr call is filed under intake/sources/live/ with a
hold (config wispr.hold_hours, default 6). `resolve` matches it to a Fathom capture by
recording-window overlap; a match marks the Wispr stub covered_by the Fathom one (no
atomization), no match after the hold makes Wispr the record. tools/intake-run/intake-run.sh
runs the whole chain on a schedule and on demand.

Wispr's Notetaker writes one NDJSON line per utterance into
`<meetings dir>/<uuid>/live.ndjson` while the call is still running (default meetings dir on
macOS: ~/Library/Application Support/Wispr Flow/meetings, override with WISPR_MEETINGS_DIR or
config wispr.meetings_dir). Each line carries the text, wall-clock start and end,
recording-relative offsets, and a speaker whose `source` is `mic` for the operator and
`system` for everyone else, often with a resolved name.

Recording state is inferred from the file's age rather than asked: Wispr exposes no status
API, and a live.ndjson that has not grown in a couple of minutes is a call that ended.

No Wispr Flow folder: every command prints "skipped: ..." and exits 0.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "intake-run"))
from intake_common import CFG, ROOT, default_scope, gws_dirs, load_terms, namespace_for, operator, own_addresses, party_for  # noqa: E402

WCFG = CFG["wispr"]
MEETINGS = Path(os.environ.get("WISPR_MEETINGS_DIR") or WCFG.get("meetings_dir")
                or "~/Library/Application Support/Wispr Flow/meetings").expanduser()
# A live call writes constantly. Silence this long means the recording stopped, not that
# nobody spoke: even a pause emits nothing, so the window is generous on purpose.
STALE_SECONDS = 150

RUNTIME = Path(__file__).resolve().parent
REPO = ROOT
LIVE_DIR = REPO / "intake" / "sources" / "live"
FATHOM_DIR = REPO / "intake" / "sources" / "fathom"
STATE = RUNTIME / "state"
FILED = STATE / "wispr-filed.json"
LOG = STATE / "wispr-bridge.log"
HOLD_HOURS = float(WCFG.get("hold_hours", 6))
MIN_UTTERANCES = int(WCFG.get("min_utterances", 20))
OP_LABEL = operator().get("speaker_label") or "OPERATOR"
OP_NAME = operator().get("name") or "the operator"


def file_since() -> str:
    """Wispr calls older than this are never filed (no backlog). Config wispr.file_since
    (YYYY-MM-DD) wins; otherwise the date of the first run is remembered in state."""
    if WCFG.get("file_since"):
        return str(WCFG["file_since"])
    marker = STATE / "file-since.txt"
    if not marker.exists():
        STATE.mkdir(parents=True, exist_ok=True)
        marker.write_text(datetime.now().strftime("%Y-%m-%d"))
    return marker.read_text().strip()


def have_wispr() -> bool:
    if not WCFG.get("enabled", True):
        print("skipped: Wispr disabled in config")
        return False
    if not MEETINGS.is_dir():
        print(f"skipped: no Wispr Flow meetings folder at {MEETINGS} (optional, see SETUP.md)")
        return False
    return True


def latest_meeting() -> Path | None:
    """The most recently written meeting folder, live or not."""
    candidates = [d for d in MEETINGS.glob("*/") if (d / "live.ndjson").exists()]
    if not candidates:
        return None
    return max(candidates, key=lambda d: (d / "live.ndjson").stat().st_mtime)


def is_recording(meeting: Path) -> bool:
    return (time.time() - (meeting / "live.ndjson").stat().st_mtime) < STALE_SECONDS


def utterances(meeting: Path) -> list[dict]:
    """Parsed lines, oldest first. A half-written last line is skipped rather than fatal:
    the file is being appended to while we read it."""
    out = []
    for line in (meeting / "live.ndjson").read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not row.get("text"):
            continue
        out.append(row)
    return out


def speaker_label(row: dict) -> str:
    sp = row.get("speaker") or {}
    if sp.get("source") == "mic":
        return OP_LABEL
    return (sp.get("name") or "THEM").upper()


def lines_since(rows: list[dict], minutes: int) -> list[str]:
    if not rows:
        return []
    cutoff = max(int(r.get("endEpochMs") or 0) for r in rows) - minutes * 60_000
    out, last_speaker, buffer = [], None, []
    for row in rows:
        if int(row.get("endEpochMs") or 0) < cutoff:
            continue
        who = speaker_label(row)
        if who != last_speaker and buffer:
            out.append(f"[{last_stamp}] {last_speaker}: {' '.join(buffer).strip()}")
            buffer = []
        if who != last_speaker:
            last_stamp = row.get("timestamp") or ""
        last_speaker = who
        buffer.append(row["text"].strip())
    if buffer:
        out.append(f"[{last_stamp}] {last_speaker}: {' '.join(buffer).strip()}")
    return out


def cmd_read(args) -> int:
    if not have_wispr():
        return 0
    meeting = latest_meeting()
    if meeting is None:
        print("[no Wispr meeting on this machine yet]")
        return 1
    rows = utterances(meeting)
    state = "RECORDING NOW" if is_recording(meeting) else "stopped"
    if args.brief:
        print(f"[{state} | read at {datetime.now():%H:%M:%S} | last {args.minutes} min | "
              "speakers as labelled by Wispr]")
    else:
        print(f"# Wispr call ({state}), {len(rows)} utterances")
        print(f"- source: {meeting.name}")
        print(f"- {OP_LABEL} = the operator's mic. Named speakers come from Wispr's own diarisation.\n")
    for line in lines_since(rows, args.minutes):
        print(line)
    return 0


def cmd_status(args) -> int:
    if not have_wispr():
        return 0
    meeting = latest_meeting()
    if meeting is None:
        print(json.dumps({"ok": False, "error": "no Wispr meetings"}))
        return 1
    rows = utterances(meeting)
    speakers = sorted({speaker_label(r) for r in rows})
    print(json.dumps({
        "ok": True,
        "meeting": meeting.name,
        "recording": is_recording(meeting),
        "utterances": len(rows),
        "speakers": speakers,
        "updated": datetime.fromtimestamp((meeting / "live.ndjson").stat().st_mtime).isoformat(timespec="seconds"),
    }, indent=2))
    return 0


# --- filing -------------------------------------------------------------------------------

def log(msg: str) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"[{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}] {msg}\n")


def z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_z(s: str) -> datetime | None:
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None
    except ValueError:
        return None


def filed() -> dict:
    try:
        return json.loads(FILED.read_text())
    except Exception:
        return {}


def slugify(s: str) -> str:
    s = "".join(c if c.isalnum() or c in " -" else " " for c in s.lower())
    return "-".join(s.split())[:60] or "call"


def calendar_events(t0: datetime, t1: datetime) -> list[dict]:
    """Events overlapping [t0, t1] across every calendar listed in config calendar.gws_config_dirs
    (deduped by iCalUID). Optional: no gws CLI or no config dirs means no calendar lookup."""
    import shutil, subprocess
    out, seen = [], set()
    if shutil.which("gws") is None:
        return out
    for d in gws_dirs("calendar"):
        params = json.dumps({"calendarId": "primary", "timeMin": z(t0), "timeMax": z(t1),
                             "singleEvents": True, "orderBy": "startTime", "maxResults": 50})
        try:
            r = subprocess.run(["gws", "calendar", "events", "list", "--params", params],
                               capture_output=True, text=True, timeout=60,
                               env={**os.environ, "GOOGLE_WORKSPACE_CLI_CONFIG_DIR": str(d)})
            data = json.loads(r.stdout[r.stdout.find("{"):], strict=False)
        except Exception:
            continue
        for e in data.get("items", []):
            key = e.get("iCalUID") or e.get("id")
            if key in seen or e.get("status") == "cancelled":
                continue
            seen.add(key)
            e["_calendar"] = d.name
            out.append(e)
    return out


def event_for(start: datetime, end: datetime) -> dict | None:
    """The calendar event that best overlaps the recording, from any configured calendar.
    Needs 30% of the call inside the event, so a call that overran or started early still matches."""
    best, best_share = None, 0.0
    for e in calendar_events(start - timedelta(hours=1), end + timedelta(minutes=30)):
        st, en = parse_z((e.get("start") or {}).get("dateTime", "")), parse_z((e.get("end") or {}).get("dateTime", ""))
        if not st or not en:
            continue  # all-day events are not meetings
        shared = (min(en, end) - max(st, start)).total_seconds()
        share = shared / max(1.0, (end - start).total_seconds())
        if share > best_share:
            best, best_share = e, share
    return best if best_share >= 0.3 else None


def event_at(when: datetime) -> dict | None:
    """Back-compat: the event around one moment."""
    return event_for(when, when + timedelta(minutes=1))


def scope_and_people(event: dict | None) -> tuple[str, list[str]]:
    if not event:
        return default_scope(), []
    from classifier import scope_of
    own = own_addresses()
    emails = [a.get("email", "") for a in (event.get("attendees") or []) if a.get("email")]
    scope, _conf, _why = scope_of({"name": event.get("summary") or "",
                                   "invitees": [{"email": e} for e in emails],
                                   "organizer": {"email": (event.get("organizer") or {}).get("email", "")}})
    people = []
    for e in emails:
        if e.lower() in own:
            continue
        node = party_for(e)
        people.append(e + (f" ([[{node}]])" if node else ""))
    return scope, people


def glossary(scope: str) -> list:
    try:
        return load_terms(scope)
    except Exception:
        return []


def annotate(text: str, terms: list) -> str:
    for pat, canon in terms:
        text = pat.sub(lambda m: f"{m.group(0)} <{canon}>", text)
    return text


WISPR_DB = MEETINGS.parent / "flow.sqlite"


def wispr_meta(meeting_id: str) -> dict:
    """Wispr's own title, participants, summary and finalized flag from its app database.
    Read through an in-memory backup of a read-only connection: never writes, never locks."""
    import sqlite3
    try:
        src = sqlite3.connect(f"file:{WISPR_DB}?mode=ro", uri=True, timeout=5)
        mem = sqlite3.connect(":memory:")
        src.backup(mem)
        src.close()
        row = mem.execute("select title, participantNames, summary, finalized from Meetings where id = ?",
                          (meeting_id,)).fetchone()
    except Exception:
        return {}
    if not row:
        return {}
    try:
        people = json.loads(row[1] or "[]")
    except ValueError:
        people = []
    return {"title": (row[0] or "").strip(), "people": [p for p in people if OP_NAME.lower() not in p.lower()],
            "summary": (row[2] or "").strip(), "finalized": bool(row[3])}


def window(rows: list[dict]) -> tuple[datetime, datetime] | None:
    starts = [int(r["startEpochMs"]) for r in rows if r.get("startEpochMs")]
    ends = [int(r["endEpochMs"]) for r in rows if r.get("endEpochMs")]
    if not starts or not ends:
        return None
    return (datetime.fromtimestamp(min(starts) / 1000, timezone.utc),
            datetime.fromtimestamp(max(ends) / 1000, timezone.utc))


def file_one(meeting: Path, scope_override: str | None = None) -> str:
    rows = utterances(meeting)
    if len(rows) < MIN_UTTERANCES:
        return f"skip {meeting.name}: {len(rows)} utterances is not a call"
    win = window(rows)
    if not win:
        return f"skip {meeting.name}: no timestamps"
    start, end = win
    meta = wispr_meta(meeting.name)
    event = event_for(start, end)
    scope, people = scope_and_people(event)
    if not people and meta.get("people"):
        people = meta["people"]
    if not event:
        # No calendar match: classify on what was said, with the same classifier the
        # Fathom connector uses.
        try:
            from classifier import scope_of
            guess, conf, _why = scope_of({"name": "", "invitees": [], "organizer": {"email": ""}},
                                         {"data": [{"speaker": speaker_label(r), "text": r["text"]} for r in rows]},
                                         {"markdownContent": ""})
            if conf >= 0.5:
                scope = guess
        except Exception:
            pass
    if scope_override:
        scope = scope_override
    title = (event or {}).get("summary") or meta.get("title") or "Call"
    local = start.astimezone()
    date = f"{local:%Y-%m-%d}"
    slug = slugify(title if title != "Call" else f"call-{local:%H%M}")
    rid = f"intake-live-{date}-{slug}"
    out = LIVE_DIR / scope / f"{date}_{slug}"
    prior = out / f"{rid}.md"
    if out.exists() and not (prior.exists() and meeting.name in prior.read_text(errors="replace")):
        slug, rid = f"{slug}-{meeting.name[:8]}", f"{rid}-{meeting.name[:8]}"
        out = LIVE_DIR / scope / f"{date}_{slug}"
    arch = out / "archive"
    arch.mkdir(parents=True, exist_ok=True)
    dur = max(1, round((end - start).total_seconds() / 60))
    mine = sum(1 for r in rows if (r.get("speaker") or {}).get("source") == "mic")
    head = (f"# {title}\n\n- Recorded with Wispr Flow (local, botless), meeting {meeting.name}\n"
            f"- Window: {local:%Y-%m-%d %H:%M} to {end.astimezone():%H:%M} ({dur} min) | scope: {scope}\n"
            f"- Participants: {', '.join(people) if people else 'no calendar event matched'}\n"
            f"- {OP_LABEL} = the operator's mic; other labels are Wispr's far-side speakers\n\n## Transcript\n\n")
    lines = lines_since(rows, 10_000)
    terms = glossary(scope)
    (arch / "transcript.md").write_text(head + "\n".join(lines) + "\n")
    (arch / "transcript.annotated.md").write_text(head + "\n".join(annotate(l, terms) for l in lines) + "\n")
    stub = out / f"{rid}.md"
    if not stub.exists():
        esc = lambda t: t.replace('"', "'")
        stub.write_text("\n".join([
            "---", f'id: "{rid}"', f'aliases: ["{rid}"]', 'type: "intake-record"',
            f'namespace: "{namespace_for(scope)}"', 'source: "live"', 'recorder: "wispr"',
            f'wispr_meeting_id: "{meeting.name}"', f'creator: "{(sorted(own_addresses()) or ["operator"])[0]}"',
            f'received_at: "{z(datetime.now(timezone.utc))}"',
            f'window_start: "{z(start)}"', f'window_end: "{z(end)}"',
            f'hold_until: "{z(end + timedelta(hours=HOLD_HOURS))}"',
            'raw_capture: "./archive/transcript.md"',
            f'summary: "{esc(title)}: botless Wispr Flow recording, {dur} min, {mine} of {len(rows)} '
            'utterances from the operator. Needs processing before it becomes knowledge."',
            'why_it_matters: "Auto-filed call awaiting signal extraction and routing."',
            'lifecycle_state: "scratch"', "confidence: 0.6", 'retrieval_class: "ephemeral"',
            'export_class: "internal"', f'created: "{date}"', "---", "",
            f"# {title}", "", "## Source", "",
            "- Platform: Wispr Flow on the operator's Mac (mic + system audio, no bot)",
            f"- Scope: {scope}",
            f"- Participants: {', '.join(people) if people else 'unknown, no calendar event matched'}",
            f"- Window: {local:%H:%M} to {end.astimezone():%H:%M} local, {dur} min",
            "- Raw capture: ./archive/transcript.md (glossary layer: ./archive/transcript.annotated.md)", "",
            "## Fathom beats Wispr", "",
            "`wispr_bridge.py resolve` checks for a Fathom capture overlapping this window. A match",
            "marks this stub `covered_by` and it is never atomized; no match after the hold makes",
            "this the record (in person, phone, no bot): atomize from it with the glossary layer.", "",
            "## Wispr summary (Wispr-generated, unreviewed)", "", meta.get("summary") or "(none)", "",
            "## Status", "", "Auto-filed by tools/live-transcript/wispr_bridge.py. Not yet processed.", "",
        ]) + "\n")
    f = filed()
    f[meeting.name] = str(out.relative_to(REPO))
    STATE.mkdir(parents=True, exist_ok=True)
    FILED.write_text(json.dumps(f, indent=1))
    log(f"filed {meeting.name} -> {out.relative_to(REPO)}")
    return f"filed {meeting.name} -> {out.relative_to(REPO)} (scope {scope})"


def cmd_file(args) -> int:
    if not have_wispr():
        return 0
    done = filed()
    if args.id:
        targets = [MEETINGS / args.id]
    else:
        targets = sorted((d for d in MEETINGS.glob("*/") if (d / "live.ndjson").exists()),
                         key=lambda d: (d / "live.ndjson").stat().st_mtime)
    since = datetime.fromisoformat(file_since()).timestamp()
    n = 0
    for m in targets:
        m = m.resolve() if m.exists() else m
        if not (m / "live.ndjson").exists():
            print(f"no such Wispr meeting: {m.name}")
            continue
        if m.name in done and not args.id:
            continue
        if (m / "live.ndjson").stat().st_mtime < since and not args.id:
            continue
        if is_recording(m):
            print(f"still recording: {m.name}")
            continue
        if wispr_meta(m.name).get("finalized") is False and not args.id:
            print(f"not finalized by Wispr yet: {m.name}")
            continue
        print(file_one(m, args.scope))
        n += 1
    if n == 0:
        print("no new finished Wispr calls")
    return 0


# --- resolve: Fathom beats Wispr --------------------------------------------------------

def frontmatter(p: Path) -> dict:
    out, n = {}, 0
    for line in p.read_text(errors="replace").splitlines():
        if line.strip() == "---":
            n += 1
            if n == 2:
                break
            continue
        m = re.match(r'^([a-z_]+):\s*"?(.*?)"?\s*$', line)
        if m and n == 1:
            out[m.group(1)] = m.group(2)
    return out


def set_fields(p: Path, fields: dict) -> None:
    """Add or replace top-level frontmatter fields, keeping everything else."""
    lines = p.read_text().splitlines()
    end = [i for i, l in enumerate(lines) if l.strip() == "---"][1]
    head, rest = lines[1:end], lines[end:]
    keys = set(fields)
    head = [l for l in head if l.split(":", 1)[0] not in keys]
    head += [f"{k}: {v}" for k, v in fields.items()]
    p.write_text("\n".join(["---"] + head + rest) + "\n")


def overlap(a0, a1, b0, b1) -> float:
    """Shared time as a share of the shorter recording."""
    shared = (min(a1, b1) - max(a0, b0)).total_seconds()
    shortest = min((a1 - a0).total_seconds(), (b1 - b0).total_seconds()) or 1
    return max(0.0, shared) / shortest


def fathom_windows() -> list[tuple[str, datetime, datetime]]:
    out = []
    for stub in FATHOM_DIR.glob("*/*/intake-fathom-*.md"):
        fm = frontmatter(stub)
        s, e = parse_z(fm.get("window_start", "")), parse_z(fm.get("window_end", ""))
        if s and e:
            out.append((fm.get("id", stub.stem), s, e))
    return out


def cmd_resolve(args) -> int:
    if not LIVE_DIR.exists():
        print("nothing to resolve: no Wispr captures filed yet")
        return 0
    now = datetime.now(timezone.utc)
    fathom = fathom_windows()
    for stub in sorted(LIVE_DIR.glob("*/*/intake-live-*.md")):
        fm = frontmatter(stub)
        if fm.get("atomized") == "true" or fm.get("recorder") != "wispr":
            continue
        s, e = parse_z(fm.get("window_start", "")), parse_z(fm.get("window_end", ""))
        if not s or not e:
            continue
        match = max(((overlap(s, e, fs, fe), fid) for fid, fs, fe in fathom), default=(0.0, None))
        rel = stub.relative_to(REPO)
        if match[0] >= 0.5:
            set_fields(stub, {"atomized": "true", "atomized_at": f'"{z(now)}"',
                              "covered_by": f'"{match[1]}"'})
            log(f"covered {rel} by {match[1]} ({match[0]:.0%} overlap)")
            print(f"covered by Fathom: {rel} -> {match[1]} ({match[0]:.0%} overlap)")
            continue
        hold = parse_z(fm.get("hold_until", ""))
        if hold and hold > now:
            if args.now and not args.expect_fathom:
                set_fields(stub, {"hold_until": f'"{z(now)}"'})
                log(f"released early (manual, no Fathom expected): {rel}")
                print(f"released, Wispr is the record: {rel}")
            else:
                why = "Fathom expected but not synced yet" if args.expect_fathom else "hold"
                print(f"held until {fm.get('hold_until')} ({why}): {rel}")
        else:
            print(f"no Fathom match, Wispr is the record: {rel}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="wispr_bridge", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("read")
    r.add_argument("--minutes", type=int, default=3)
    r.add_argument("--brief", action="store_true")
    r.set_defaults(func=cmd_read)
    s = sub.add_parser("status")
    s.set_defaults(func=cmd_status)
    f = sub.add_parser("file")
    f.add_argument("--id", help="one Wispr meeting folder id (default: every new finished call)")
    f.add_argument("--scope", help="scope override: a scope slug from the config, e.g. work")
    f.set_defaults(func=cmd_file)
    r2 = sub.add_parser("resolve")
    r2.add_argument("--now", action="store_true", help="manual run: release the hold when no Fathom is expected")
    r2.add_argument("--expect-fathom", action="store_true", help="Fathom was on the call: keep waiting for it")
    r2.set_defaults(func=cmd_resolve)
    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
