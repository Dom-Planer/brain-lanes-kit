#!/usr/bin/env python3
"""Intake health: silence means healthy.

    health.py mark <source> <ok|fail> [detail]   record one connector run (intake-run.sh)
    health.py check                              notify once a day per source that has not
                                                 synced successfully for 24h (macOS notification,
                                                 printed to the terminal elsewhere)
    health.py status [--stale-only]              one line per source, for /orient

A source is stale when its last SUCCESSFUL run is over 24 hours old (six 4-hour runs in a
row failed, or the Mac was off). Quiet sources with nothing new are not stale: success means
the connector ran and answered, not that it found something. A source that was never
configured (so intake-run.sh never marked it) is not tracked and never stale.
"""
import json, subprocess, sys, time
from datetime import datetime
from pathlib import Path

STATE = Path(__file__).resolve().parent / "state" / "health.json"
STALE_S = 24 * 3600


def load():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def save(d):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(d, indent=1))


def ago(ts):
    if not ts:
        return "never"
    h = (time.time() - ts) / 3600
    return f"{h:.0f}h ago" if h < 48 else f"{h / 24:.0f}d ago"


def tracked(d):
    return [s for s, e in d.items() if e.get("last_run")]


def stale(d):
    return [s for s in tracked(d) if time.time() - (d.get(s, {}).get("last_ok") or 0) > STALE_S]


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    d = load()
    if cmd == "mark":
        src, ok = sys.argv[2], sys.argv[3] == "ok"
        e = d.setdefault(src, {})
        e["last_run"] = time.time()
        if ok:
            e["last_ok"], e["last_error"] = time.time(), None
        else:
            e["last_error"] = " ".join(sys.argv[4:])[:200] or "failed"
        save(d)
    elif cmd == "check":
        today = datetime.now().strftime("%Y-%m-%d")
        for s in stale(d):
            e = d.setdefault(s, {})
            if e.get("notified") == today:
                continue
            msg = f"{s} has not synced since {ago(e.get('last_ok'))}" + (f": {e['last_error']}" if e.get("last_error") else "")
            if sys.platform == "darwin":
                subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "Infinite Intake"'], timeout=10)
            else:
                print(f"Infinite Intake: {msg}")
            e["notified"] = today
        save(d)
    else:
        only = "--stale-only" in sys.argv
        bad = stale(d)
        if not tracked(d):
            print("no sources have run yet")
        for s in tracked(d):
            if only and s not in bad:
                continue
            e = d.get(s, {})
            flag = "STALE" if s in bad else "ok"
            print(f"{flag:5} {s}: last success {ago(e.get('last_ok'))}" + (f" (last error: {e['last_error']})" if e.get("last_error") else ""))


if __name__ == "__main__":
    main()
