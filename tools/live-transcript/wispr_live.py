#!/usr/bin/env python3
"""Read the live transcript of the call Wispr Flow is recording right now.

Wispr Flow writes each utterance to disk as the call runs:
  ~/Library/Application Support/Wispr Flow/meetings/<meeting-id>/live.ndjson
The Wispr MCP connector only returns the transcript after the meeting is finalized, so
mid-call this file is the only live source. Speaker source "mic" = the operator, "system" = the
far side (ids 1001, 1002, ... are distinct remote voices, unnamed until Wispr finalizes).

Usage: wispr_live.py [--minutes N]   (default: whole call)
Exit 2 when no Wispr meeting was written in the last 15 minutes.
"""
import json, os, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "intake-run"))
from intake_common import CFG, operator  # noqa: E402

ROOT = Path(os.environ.get("WISPR_MEETINGS_DIR") or CFG["wispr"].get("meetings_dir")
            or "~/Library/Application Support/Wispr Flow/meetings").expanduser()
OP_LABEL = operator().get("speaker_label") or "OPERATOR"
FRESH_S = 15 * 60


def latest_live():
    if not ROOT.is_dir():
        return None
    files = sorted(ROOT.glob("*/live.ndjson"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files or time.time() - files[0].stat().st_mtime > FRESH_S:
        return None
    return files[0]


def main():
    minutes = None
    if "--minutes" in sys.argv:
        minutes = float(sys.argv[sys.argv.index("--minutes") + 1])
    f = latest_live()
    if not f:
        print("NO_LIVE_WISPR_CALL")
        sys.exit(2)
    rows = []
    for line in f.open(encoding="utf-8"):
        d = json.loads(line)
        if "text" in d:
            rows.append(d)
    if not rows:
        print(f"WISPR LIVE {f.parent.name}: recording, nothing transcribed yet")
        return
    cutoff = rows[-1]["endEpochMs"] - minutes * 60000 if minutes else 0
    age = int(time.time() - f.stat().st_mtime)
    print(f"WISPR LIVE meeting={f.parent.name} at={rows[-1]['timestamp']} last_write={age}s ago")
    print(f"{OP_LABEL} = the operator (mic), THEM-n = far side voices\n")
    for d in rows:
        if d["endEpochMs"] < cutoff:
            continue
        sp = d["speaker"]
        who = OP_LABEL if sp.get("source") == "mic" else f"THEM-{str(sp.get('id', ''))[-1]}"
        print(f"{d['timestamp']} {who}: {d['text'].strip()}")


if __name__ == "__main__":
    main()
