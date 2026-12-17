#!/usr/bin/env python3
"""Weekly digest spot-check. Runs from intake-run.sh once per ISO week.

Picks 3 random comms digests written in the last 7 days (calls and email; not agent notes), and has a fresh model (sonnet, no tools, no connectors) compare each digest with
its raw capture: anything invented, wrong names, numbers or dates, or a missed commitment.
Report: tools/intake-run/state/quality-<week>.txt. A Mac notification only when it finds a
problem. Silence = the sample was clean.
"""
import json, os, random, re, subprocess, time
from datetime import datetime
from pathlib import Path

import shutil, sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from intake_common import ROOT  # noqa: E402

REPO = ROOT
STATE = HERE / "state"


def main():
    if shutil.which("claude") is None:
        print("skipped: claude CLI not found")
        return
    week = datetime.now().strftime("%G-W%V")
    STATE.mkdir(parents=True, exist_ok=True)
    report = STATE / f"quality-{week}.txt"
    if report.exists():
        return
    cutoff = time.time() - 7 * 86400
    pool = [p for p in REPO.glob("knowledge/*/comms/*.md")
            if p.stat().st_mtime > cutoff and re.search(r"-(call|email)-", p.name)]
    if not pool:
        return
    out, problems = [f"# Digest spot-check {week}", ""], 0
    for p in random.sample(pool, min(3, len(pool))):
        text = p.read_text(errors="replace")
        m = re.search(r'^raw_capture:\s*"?([^"\n]+)"?', text, re.M)
        raw = REPO / m.group(1) if m else None
        if not raw or not raw.exists():
            out += [f"## {p.name}", "", "SKIPPED: raw capture not found", ""]
            continue
        prompt = (f"Compare a meeting/message DIGEST against its RAW source. Reply in this exact form:\n"
                  f"VERDICT: OK or PROBLEMS\n- <each problem: invented fact, wrong name/number/date, missed commitment>\n\n"
                  f"DIGEST:\n{text[:8000]}\n\nRAW:\n{raw.read_text(errors='replace')[:60000]}")
        env = {**os.environ, "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}
        r = subprocess.run(["claude", "-p", "--model", "sonnet", "--strict-mcp-config", "--permission-mode", "default"],
                           input=prompt, capture_output=True, text=True, timeout=600, env=env, cwd=str(STATE))
        verdict = r.stdout.strip() or "NO ANSWER"
        problems += "VERDICT: PROBLEMS" in verdict
        out += [f"## {p.relative_to(REPO)}", "", verdict, ""]
    STATE.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(out) + "\n")
    if problems:
        msg = f"{problems} of 3 sampled digests have problems; see {report.name}"
        if sys.platform == "darwin":
            subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "Infinite Intake"'], timeout=10)
        else:
            print(f"Infinite Intake: {msg}")
    print(f"quality check {week}: {problems} problem digest(s)")


if __name__ == "__main__":
    main()
