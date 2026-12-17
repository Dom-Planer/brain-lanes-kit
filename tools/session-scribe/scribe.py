#!/usr/bin/env python3
"""Session scribe: keeps every session's ledger written, deterministically.

Agents forget to update their ledger and nobody closes sessions, so writing it cannot depend
on the agent. This script reads the new part of a session transcript (Claude Code or Codex),
asks a small model (haiku, no tools, no connectors) for a short distilled entry, and appends
it to the session's ledger record in sessions/active/, creating the record if the session
never opened one. Triggers: an optional Claude Code Stop hook (near real time, detached; see
SETUP.md) and the scheduled intake run (`--sweep`, catches Codex and anything the hook missed).

Each entry ends with a Scopes block; tools/session-scribe/export.py turns those lines into
agent-sourced notes in each scope's comms history.

Only sessions whose working directory is inside this brain are recorded.

    scribe.py --session <id> --transcript <path>     one session (hook)
    scribe.py --sweep                                every recently active session
"""
from __future__ import annotations

import argparse, fcntl, json, os, re, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "intake-run"))
from intake_common import ROOT, operator, scopes  # noqa: E402

REPO = ROOT
ACTIVE = REPO / "sessions" / "active"
STATE = HERE / "state"
OFFSETS = STATE / "offsets.json"
LOG = STATE / "scribe.log"
ROOTS = [Path.home() / ".claude" / "projects", Path.home() / ".codex" / "sessions"]
WORKSPACE = str(REPO)
PROJECT_DIR_KEY = re.sub(r"[^A-Za-z0-9]", "-", WORKSPACE)   # how Claude Code names this brain's project dir
MIN_HUMAN_TURNS = 2          # write after this many new human turns...
IDLE_FLUSH_S = 30 * 60       # ...or after 30 quiet minutes with at least one
MAX_DELTA_CHARS = 40_000
HUMAN_ENTRY = {"claude-desktop", "cli", "claude-vscode", "claude-code"}
SCOPES = list(scopes())
OP_NAME = operator().get("name") or "the operator"


def log(msg):
    STATE.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"[{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}] {msg}\n")


def strip_noise(t: str) -> str:
    t = re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S)
    t = re.sub(r"<(local-command|command)-[a-z]+>.*?</\1-[a-z]+>", "", t, flags=re.S)
    return t.strip()


def parse(path: Path, start: int):
    """-> (kind, meta, items, end_line). items: (role, text). Tool output is skipped;
    tool calls keep only their name and target so the model sees what was touched."""
    kind = "codex" if ".codex" in str(path) else "claude"
    meta, items, n = {}, [], 0
    with path.open(errors="replace") as f:
        for n, line in enumerate(f, 1):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if kind == "claude":
                if d.get("type") == "custom-title":
                    meta["title"] = d.get("customTitle")
                if d.get("type") in ("user", "assistant") and not meta.get("entry"):
                    meta.update(entry=d.get("entrypoint"), cwd=d.get("cwd"), sid=d.get("sessionId"))
                msg = d.get("message") or {}
                if n <= start and d.get("type") == "assistant" and isinstance(msg.get("content"), list):
                    for b in msg["content"]:
                        fp = str((b.get("input") or {}).get("file_path") or "") if b.get("type") == "tool_use" else ""
                        if "/sessions/active/" in fp and fp.endswith(".md") and "/templates/" not in fp:
                            meta.setdefault("ledgers", []).append(fp)
                if n <= start or d.get("isSidechain") or d.get("isMeta"):
                    continue
                content = msg.get("content")
                if d.get("type") == "user" and d.get("turnOrigin", "human") == "human":
                    if isinstance(content, str):
                        txt = strip_noise(content)
                        if txt:
                            items.append(("OPERATOR", txt))
                    elif isinstance(content, list):
                        txt = strip_noise(" ".join(b.get("text", "") for b in content if b.get("type") == "text"))
                        if txt:
                            items.append(("OPERATOR", txt))
                elif d.get("type") == "assistant" and isinstance(content, list):
                    for b in content:
                        if b.get("type") == "text" and b.get("text", "").strip():
                            items.append(("AGENT", b["text"].strip()))
                        elif b.get("type") == "tool_use":
                            inp = b.get("input") or {}
                            fp = str(inp.get("file_path") or "")
                            if "/sessions/active/" in fp and fp.endswith(".md") and "/templates/" not in fp:
                                meta.setdefault("ledgers", []).append(fp)
                            tgt = inp.get("file_path") or inp.get("description") or inp.get("url") or ""
                            items.append(("TOOL", f"{b.get('name')} {str(tgt)[:120]}"))
            else:
                if d.get("type") == "session_meta":
                    p = d["payload"]
                    meta.update(entry=p.get("originator"), cwd=p.get("cwd"), sid=p.get("id"))
                if n <= start or d.get("type") != "response_item":
                    continue
                p = d.get("payload") or {}
                if p.get("type") == "message" and p.get("role") in ("user", "assistant"):
                    txt = strip_noise(" ".join(c.get("text", "") for c in p.get("content", [])))
                    if txt and not txt.startswith("<environment_context>"):
                        items.append(("OPERATOR" if p["role"] == "user" else "AGENT", txt))
    return kind, meta, items, n


def human_session(kind, meta) -> bool:
    if not str(meta.get("cwd") or "").startswith(WORKSPACE):
        return False
    if kind == "claude":
        return meta.get("entry") in HUMAN_ENTRY
    return "exec" not in str(meta.get("entry") or "").lower()


def adopt(sid: str, own: Path) -> Path:
    """The agent wrote its own ledger: stamp the session id on it and fold any auto ledger in."""
    text = own.read_text()
    if "runtime_session_id" not in text[:3000] and text.startswith("---"):
        text = text.replace("---\n", f'---\nruntime_session_id: "{sid}"\n', 1)
    elif re.search(r'runtime_session_id:\s*""', text[:3000]):
        text = re.sub(r'runtime_session_id:\s*""', f'runtime_session_id: "{sid}"', text, count=1)
    for auto in ACTIVE.glob("*.md"):
        if auto == own:
            continue
        a = auto.read_text(errors="replace")
        if 'surface: "auto"' in a[:2000] and re.search(rf'runtime_session_id:\s*"{re.escape(sid)}"', a[:2000]):
            log_part = a.split("## Auto log", 1)[1] if "## Auto log" in a else ""
            if "## Auto log" not in text:
                text = text.rstrip() + "\n\n## Auto log\n"
            text = text.rstrip() + "\n" + log_part.rstrip() + "\n"
            auto.unlink()
            log(f"merged auto ledger {auto.name} into {own.name}")
    own.write_text(text)
    return own


def ledger_for(sid: str, title: str | None, own: list[str] | None = None) -> Path:
    for fp in reversed(own or []):
        p = Path(fp)
        if p.exists() and p.parent == ACTIVE:
            other = re.search(r'runtime_session_id:\s*"([^"]+)"', p.read_text(errors="replace")[:3000])
            if other and other.group(1) != sid:
                continue  # the agent edited another session's ledger (e.g. a closeout); not this one's
            return adopt(sid, p)
    for p in ACTIVE.glob("*.md"):
        head = p.read_text(errors="replace")[:3000]
        if re.search(rf'runtime_session_id:\s*"?{re.escape(sid)}"?', head):
            return p
    date = datetime.now().strftime("%Y-%m-%d")
    slug = re.sub(r"[^a-z0-9]+", "-", (title or f"session-{sid[:8]}").lower()).strip("-")[:50] or sid[:8]
    p = ACTIVE / f"{date}-{slug}.md"
    if p.exists():
        p = ACTIVE / f"{date}-{slug}-{sid[:6]}.md"
    p.write_text(f"""---
session_id: "session-{date}-{slug}"
runtime_session_id: "{sid}"
date: "{date}"
topic: "{slug}"
status: "active"
surface: "auto"
operator: "the-operator"
goal: "Auto-registered by tools/session-scribe: the session never opened a ledger record."
transcript_paths:
  - "runtime transcript (session id above)"
---

## Goal

Auto-registered. See the auto log below.

## Auto log
""")
    log(f"created ledger {p.name} for {sid}")
    return p


def distill(items, title) -> str | None:
    lines, total = [], 0
    for role, txt in reversed(items):  # newest first, then flip, so a cap keeps the latest work
        t = txt if len(txt) < 4000 else txt[:4000] + " [...]"
        total += len(t)
        if total > MAX_DELTA_CHARS:
            lines.append("[earlier part of this stretch omitted]")
            break
        lines.append(f"{role}: {t}")
    convo = "\n".join(reversed(lines))
    prompt = f"""You keep the work ledger for an AI work session (title: {title or 'untitled'}).
Below is the newest stretch of the conversation between {OP_NAME} (the operator) and the agent, with tool calls reduced to names and targets.
Write a SHORT ledger entry in exactly this format, plain words, only facts present below, no invention:

Worked on: <one line>
Done: <what was actually completed, files or systems changed; "nothing yet" if none>
Decided: <decisions {OP_NAME} made or approved; "none" if none>
Open: <what is still pending or waiting on someone; "none" if none>
Scopes:
- <scope-slug>: <one line a status reader needs: what moved in this scope>

Scope slugs: {", ".join(SCOPES)}. List only scopes whose work actually moved; write "- none" if nothing scope-relevant.

CONVERSATION:
{convo}
"""
    env = {**os.environ, "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}
    try:
        r = subprocess.run(["claude", "-p", "--model", "haiku", "--strict-mcp-config", "--permission-mode", "default"],
                           input=prompt, capture_output=True, text=True, timeout=240, env=env, cwd=str(STATE))
    except Exception as e:
        log(f"distill failed: {e}")
        return None
    out = r.stdout.strip()
    return out if out.startswith("Worked on:") else None


def process(transcript: Path, force: bool = False) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    lock = open(STATE / f".lock-{transcript.stem[:40]}", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return  # another scribe is on this session
    offsets = json.loads(OFFSETS.read_text()) if OFFSETS.exists() else {}
    key = str(transcript)
    kind, meta, items, end = parse(transcript, offsets.get(key, 0))
    if not meta.get("sid") or not human_session(kind, meta):
        offsets[key] = end
        OFFSETS.write_text(json.dumps(offsets, indent=1))
        return
    human = sum(1 for r, _ in items if r == "OPERATOR")
    idle = time.time() - transcript.stat().st_mtime
    if human == 0 or (human < MIN_HUMAN_TURNS and idle < IDLE_FLUSH_S and not force):
        return
    entry = distill(items, meta.get("title"))
    if not entry:
        return
    ledger = ledger_for(meta["sid"], meta.get("title"), meta.get("ledgers"))
    text = ledger.read_text()
    n = len(re.findall(r"<!-- scribe:", text)) + 1
    if "## Auto log" not in text:
        text = text.rstrip() + "\n\n## Auto log\n"
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    text = text.rstrip() + f"\n\n### {stamp} ({kind})\n<!-- scribe:{meta['sid']}:{n} -->\n{entry}\n"
    ledger.write_text(text)
    offsets[key] = end
    OFFSETS.write_text(json.dumps(offsets, indent=1))
    log(f"wrote entry {n} to {ledger.name} ({human} human turns)")


def sweep():
    import shutil
    if shutil.which("claude") is None:
        print("skipped: claude CLI not found (the scribe needs it, see SETUP.md)")
        return
    cutoff = time.time() - 26 * 3600
    for root in ROOTS:
        if not root.is_dir():
            continue
        for p in root.rglob("*.jsonl"):
            if "subagents" in p.parts or p.stat().st_mtime < cutoff:
                continue
            if ".claude" in str(p) and PROJECT_DIR_KEY not in str(p):
                continue
            try:
                process(p, force=time.time() - p.stat().st_mtime > IDLE_FLUSH_S)
            except Exception as e:
                log(f"sweep error {p.name}: {e}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--transcript")
    ap.add_argument("--session")
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--hook", action="store_true", help="read Claude Code hook JSON on stdin, detach, return")
    ap.add_argument("--force", action="store_true", help="write now even below the turn threshold (PreCompact)")
    a = ap.parse_args()
    if a.hook:
        try:
            d = json.load(sys.stdin)
        except Exception:
            sys.exit(0)
        tp = d.get("transcript_path")
        if tp and os.path.exists(tp):
            subprocess.Popen([sys.executable, __file__, "--transcript", tp] + (["--force"] if a.force else []),
                             stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        sys.exit(0)
    if a.sweep:
        sweep()
    elif a.transcript:
        process(Path(a.transcript), force=a.force)
