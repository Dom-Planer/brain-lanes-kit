#!/usr/bin/env python3
"""Email -> Infinite Intake connector. Read-only.

For each Google Workspace CLI (gws) config directory listed in config email.gws_config_dirs,
list threads updated since the last run (skipping Gmail's promotions, social, updates and
forums tabs), and KEEP a thread only when it is a real conversation:

    a participant's domain maps to a scope (config scopes.<scope>.domains)   OR
    a participant is a person already in the brain (parties/)                OR
    the operator wrote in the thread and at least one other human is on it

and it is not noise (no-reply senders, newsletters with List-Unsubscribe that the operator
never answered, calendar invitation mail). Everything else leaves no trace.

A kept thread is captured once it has been quiet for email.settle_hours (--now skips the
wait) under intake/sources/email/<scope>/<date>_<subject>/ in the connector shape (stub plus
archive/transcript.md plus transcript.annotated.md). A later reply rewrites the capture and
re-queues it, so the digest is refreshed in place. The connector never atomizes.

No gws CLI, or no config directory that exists: prints "skipped: ..." and exits 0.
"""
from __future__ import annotations

import argparse, base64, html, json, os, re, shutil, subprocess, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "intake-run"))
from classifier import DOMAIN_TO_SCOPE, scope_of  # noqa: E402
from intake_common import CFG, ROOT, default_scope, gws_dirs, load_terms, namespace_for, own_addresses, party_for  # noqa: E402

RUNTIME = Path(__file__).resolve().parent
REPO = ROOT
OUT = REPO / "intake" / "sources" / "email"
STATE = RUNTIME / "state"
CAPTURED = STATE / "captured.json"
LAST_RUN = STATE / "last_run.json"
OWN = own_addresses()   # the operator's own addresses, from config operator.own_emails
SETTLE_HOURS = int(CFG["email"].get("settle_hours", 6))
FIRST_LOOKBACK_DAYS = int(CFG["email"].get("first_lookback_days", 14))
NOISE_LOCAL = re.compile(r"^(no-?reply|do-?not-?reply|notifications?|mailer-daemon|postmaster|alerts?|"
                         r"newsletter|news|digest|updates?|info|marketing|hello|team|support|billing|"
                         r"calendar-notification|invitations?|drive-shares-dm-noreply|comments-noreply)\b", re.I)
INVITE_SUBJECT = re.compile(r"^(invitation|updated invitation|accepted|declined|tentatively accepted|"
                            r"canceled event|cancelled event|new event|proposed new time|appointment booked|"
                            r"appointment (cancell?ed|rescheduled)|reminder\b|reminder:)", re.I)


def log(msg: str) -> None:
    print(f"[{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}] {msg}", flush=True)


def gws(account_dir: Path, *args: str) -> dict:
    r = subprocess.run(["gws", *args], capture_output=True, text=True, timeout=120,
                       env={**os.environ, "GOOGLE_WORKSPACE_CLI_CONFIG_DIR": str(account_dir)})
    out = r.stdout
    try:
        return json.loads(out[out.find("{"):], strict=False)
    except Exception:
        return {"error": {"message": (r.stderr or out)[:200]}}


def load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def addrs(value: str) -> list[str]:
    return [a.lower() for a in re.findall(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+", value or "")]


def header(msg: dict, name: str) -> str:
    for h in (msg.get("payload") or {}).get("headers", []):
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


def body_text(payload: dict) -> str:
    """Plain text of a message: text/plain preferred, HTML stripped as fallback."""
    plain, htm = [], []

    def walk(p):
        mime, data = p.get("mimeType", ""), (p.get("body") or {}).get("data")
        if data and mime in ("text/plain", "text/html"):
            txt = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace")
            (plain if mime == "text/plain" else htm).append(txt)
        for c in p.get("parts") or []:
            walk(c)
    walk(payload)
    if plain:
        txt = "\n".join(plain)
    else:
        txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", "\n".join(htm), flags=re.S | re.I)
        txt = html.unescape(re.sub(r"<br\s*/?>|</p>|</div>", "\n", txt, flags=re.I))
        txt = re.sub(r"<[^>]+>", " ", txt)
    keep = []
    for line in txt.splitlines():  # drop the quoted history every reply carries
        if re.match(r"^\s*>", line):
            continue
        if re.match(r"^\s*(On .{5,200} wrote:|-----Original Message-----|From: .+@.+)\s*$", line):
            break
        keep.append(line.rstrip())
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip()
    return out[:4000] + (" [...]" if len(out) > 4000 else "")


def slugify(s: str) -> str:
    s = re.sub(r"^(re|fwd?|fw)\s*:\s*", "", s.strip(), flags=re.I)
    s = "".join(c if c.isalnum() or c in " -" else " " for c in s.lower())
    return "-".join(s.split())[:60] or "email"


def judge(msgs: list[dict]) -> tuple[bool, str, str]:
    """(keep, scope, reason) for one thread."""
    subject = header(msgs[0], "Subject")
    if INVITE_SUBJECT.match(subject):
        return False, "", "calendar invitation mail"
    people, senders, own_wrote, listy = set(), set(), False, False
    for m in msgs:
        frm = addrs(header(m, "From"))
        senders.update(frm)
        own_wrote |= any(a in OWN for a in frm)
        listy |= bool(header(m, "List-Unsubscribe") or header(m, "List-Id"))
        for h in ("From", "To", "Cc"):
            people.update(addrs(header(m, h)))
    others = {a for a in people if a not in OWN}
    humans = {a for a in others if not NOISE_LOCAL.match(a.split("@")[0])}
    if not humans:
        return False, "", "no human besides the operator"
    if listy and not own_wrote:
        return False, "", "newsletter or list mail the operator never answered"
    if not own_wrote and all(NOISE_LOCAL.match(s.split("@")[0]) for s in senders if s not in OWN):
        return False, "", "automated sender"
    client = next((DOMAIN_TO_SCOPE[a.split("@")[1]] for a in humans if a.split("@")[1] in DOMAIN_TO_SCOPE), None)
    known = next((a for a in humans if party_for(a)), None)
    if not (client or known or own_wrote):
        return False, "", "no scope match, no known person, operator never wrote"
    if client:
        return True, client, "scope domain"
    scope, _conf, _why = scope_of({"name": subject, "invitees": [{"email": a} for a in humans],
                                   "organizer": {"email": ""}})
    return True, scope or default_scope(), "known person" if known else "operator replied"


def render(msgs: list[dict], account: str, subject: str, terms: list | None) -> str:
    lines = [f"# {subject}", "", f"- Inbox: {account}", f"- Messages: {len(msgs)}", "", "## Thread", ""]
    for m in msgs:
        when = datetime.fromtimestamp(int(m.get("internalDate", "0")) / 1000, timezone.utc).astimezone()
        lines += [f"### {when:%Y-%m-%d %H:%M} | From: {header(m, 'From')}",
                  f"To: {header(m, 'To')}" + (f" | Cc: {header(m, 'Cc')}" if header(m, "Cc") else ""), ""]
        txt = body_text(m.get("payload") or {})
        if terms:
            for pat, canon in terms:
                txt = pat.sub(lambda x: f"{x.group(0)} <{canon}>", txt)
        lines += [txt, ""]
    return "\n".join(lines) + "\n"


def write_capture(account: str, tid: str, msgs: list[dict], scope: str, reason: str, prior: str | None) -> str:
    subject = header(msgs[0], "Subject") or "(no subject)"
    first = datetime.fromtimestamp(int(msgs[0].get("internalDate", "0")) / 1000, timezone.utc).astimezone()
    date, slug = f"{first:%Y-%m-%d}", slugify(subject)
    out = REPO / prior if prior else OUT / scope / f"{date}_{slug}"
    if not prior and out.exists():
        out = OUT / scope / f"{date}_{slug}-{tid[-6:]}"
        slug = f"{slug}-{tid[-6:]}"
    stub = next(out.glob("intake-email-*.md"), None) if out.exists() else None
    rid = stub.stem if stub else f"intake-email-{date}-{slug}"
    (out / "archive").mkdir(parents=True, exist_ok=True)
    (out / "archive" / "transcript.md").write_text(render(msgs, account, subject, None))
    (out / "archive" / "transcript.annotated.md").write_text(render(msgs, account, subject, load_terms(scope)))
    last = datetime.fromtimestamp(int(msgs[-1].get("internalDate", "0")) / 1000, timezone.utc)
    people = sorted({a for m in msgs for h in ("From", "To", "Cc") for a in addrs(header(m, h)) if a not in OWN})
    if stub:  # a new reply: refresh the capture and re-queue it so the digest is rewritten in place
        keep = [l for l in stub.read_text().splitlines()
                if not re.match(r"^(atomized|atomized_at|atomized_to|digest|message_count|last_message_at):", l)]
        end = [i for i, l in enumerate(keep) if l.strip() == "---"][1]
        keep[end:end] = [f"message_count: {len(msgs)}", f'last_message_at: "{last:%Y-%m-%dT%H:%M:%SZ}"']
        stub.write_text("\n".join(keep) + "\n")
        return f"updated {out.relative_to(REPO)} ({len(msgs)} messages)"
    esc = lambda t: t.replace('"', "'")
    (out / f"{rid}.md").write_text("\n".join([
        "---", f'id: "{rid}"', f'aliases: ["{rid}"]', 'type: "intake-record"', f'namespace: "{namespace_for(scope)}"',
        'source: "email"', f'inbox: "{account}"', f'gmail_thread_id: "{tid}"',
        f'received_at: "{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"',
        f"message_count: {len(msgs)}", f'last_message_at: "{last:%Y-%m-%dT%H:%M:%SZ}"',
        'raw_capture: "./archive/transcript.md"',
        f'summary: "Email thread: {esc(subject)[:120]}. Kept because: {reason}. Needs processing."',
        'why_it_matters: "Email conversation awaiting digest."', 'lifecycle_state: "scratch"',
        "confidence: 0.6", 'retrieval_class: "ephemeral"', 'export_class: "internal"', f'created: "{date}"',
        "---", "", f"# {subject}", "", f"- Inbox: {account}", f"- Scope: {scope} ({reason})",
        f"- People: {', '.join(people)}", "- Raw capture: ./archive/transcript.md", "",
    ]) + "\n")
    return f"captured {out.relative_to(REPO)} ({scope}, {reason})"


def run(now_mode: bool, dry: bool) -> int:
    if not CFG["email"].get("enabled", True):
        log("skipped: email disabled in config")
        return 0
    if shutil.which("gws") is None:
        log("skipped: gws CLI not found (see SETUP.md, email is optional)")
        return 0
    accounts = gws_dirs("email")
    if not accounts:
        log("skipped: no gws config dir found from config email.gws_config_dirs (see SETUP.md)")
        return 0
    if not OWN:
        log("WARN: config operator.own_emails is empty; threads cannot be told apart from the operator's own")
    STATE.mkdir(parents=True, exist_ok=True)
    captured, last_run = load(CAPTURED, {}), load(LAST_RUN, {})
    started = datetime.now(timezone.utc)
    settle_before = started - timedelta(hours=0 if now_mode else SETTLE_HOURS)
    kept = skipped = waiting = 0
    for d in accounts:
        account = d.name
        since = last_run.get(account) or (started - timedelta(days=FIRST_LOOKBACK_DAYS)).timestamp()
        since -= 86400  # overlap a day: a thread waiting to settle is re-checked
        q = (f"after:{int(since)} -category:promotions -category:social -category:updates "
             "-category:forums -in:chats -in:spam -in:trash")
        token, threads = None, []
        while True:
            params = {"userId": "me", "q": q, "maxResults": 100}
            if token:
                params["pageToken"] = token
            res = gws(d, "gmail", "users", "threads", "list", "--params", json.dumps(params))
            if "error" in res:
                log(f"{account}: list failed: {res['error'].get('message')}")
                break
            threads += res.get("threads", [])
            token = res.get("nextPageToken")
            if not token or len(threads) >= 1000:
                break
        log(f"{account}: {len(threads)} thread(s) since {datetime.fromtimestamp(since, timezone.utc):%Y-%m-%d %H:%M}")
        ok = True
        for t in threads:
            tid = t["id"]
            key = f"{account}:{tid}"
            prev = captured.get(key) or {}
            res = gws(d, "gmail", "users", "threads", "get", "--params",
                      json.dumps({"userId": "me", "id": tid, "format": "full"}))
            msgs = [m for m in res.get("messages", []) if "DRAFT" not in (m.get("labelIds") or [])]
            if not msgs:
                continue
            if prev.get("count") == len(msgs):
                continue
            keep, scope, reason = judge(msgs)
            if not keep:
                skipped += 1
                continue
            last = datetime.fromtimestamp(int(msgs[-1].get("internalDate", "0")) / 1000, timezone.utc)
            if last > settle_before:
                waiting += 1
                ok = False  # do not advance past a thread still settling
                continue
            if dry:
                log(f"WOULD KEEP [{scope}] {header(msgs[0], 'Subject')[:80]} ({reason}, {len(msgs)} msgs)")
                kept += 1
                continue
            msg = write_capture(account, tid, msgs, scope, reason, prev.get("path"))
            path = re.search(r"(intake/\S+)", msg).group(1)
            captured[key] = {"count": len(msgs), "path": path}
            kept += 1
            log(msg)
        if not dry:
            if ok:
                last_run[account] = started.timestamp()
            CAPTURED.write_text(json.dumps(captured, indent=1))
            LAST_RUN.write_text(json.dumps(last_run, indent=1))
    log(f"Done. kept={kept} skipped={skipped} waiting_to_settle={waiting}{' (dry run)' if dry else ''}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--now", action="store_true", help="skip the settle wait (manual pull)")
    ap.add_argument("--dry-run", action="store_true", help="judge and report, write nothing")
    a = ap.parse_args()
    sys.exit(run(a.now, a.dry_run))
