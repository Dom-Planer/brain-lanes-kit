#!/usr/bin/env python3
"""Shared helpers for Infinite Intake: brain root, config, scopes, people lookup, glossary.

Nothing here is specific to one person. Everything personal comes from the config file:
tools/intake-run/config.json (your copy) or config.example.json (the shipped default), or the
file named by the INTAKE_CONFIG environment variable. The brain root is BRAIN_ROOT if set,
otherwise the repository this file lives in.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ["BRAIN_ROOT"]).expanduser().resolve() if os.environ.get("BRAIN_ROOT") else HERE.parents[1]
TOOLS = HERE.parent

DEFAULTS = {
    "operator": {"name": "Operator", "speaker_label": "OPERATOR", "own_emails": [], "own_domains": []},
    "default_scope": "personal",
    "scopes": {"personal": {"namespace": "personal-operator", "domains": [], "hints": []}},
    "fathom": {"enabled": True, "lookback_days": 14},
    "email": {"enabled": True, "gws_config_dirs": [], "settle_hours": 6, "first_lookback_days": 14},
    "wispr": {"enabled": True, "meetings_dir": "~/Library/Application Support/Wispr Flow/meetings",
              "hold_hours": 6, "min_utterances": 20, "file_since": None},
    "calendar": {"gws_config_dirs": []},
    "glossary_path": "tools/intake-run/glossary.txt",
    "auto_commit": True,
}


def config_path() -> Path | None:
    env = os.environ.get("INTAKE_CONFIG")
    for p in ([Path(env).expanduser()] if env else [HERE / "config.json", HERE / "config.example.json"]):
        if p.exists():
            return p
    return None


def config() -> dict:
    p = config_path()
    user = json.loads(p.read_text()) if p else {}
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


CFG = config()


def operator() -> dict:
    return CFG["operator"]


def scopes() -> dict:
    return CFG["scopes"]


def default_scope() -> str:
    d = CFG.get("default_scope")
    return d if d in scopes() else next(iter(scopes()))


def namespace_for(scope: str) -> str:
    return (scopes().get(scope) or {}).get("namespace") or "personal-operator"


def expand_dir(p: str) -> Path:
    return Path(os.path.expandvars(p)).expanduser()


def gws_dirs(key: str) -> list[Path]:
    """Existing gws config dirs listed under CFG[key]['gws_config_dirs']."""
    return [d for d in (expand_dir(x) for x in CFG.get(key, {}).get("gws_config_dirs", [])) if d.is_dir()]


def own_addresses() -> set[str]:
    return {e.lower() for e in operator().get("own_emails", [])}


def own_domains() -> set[str]:
    return {d.lower() for d in operator().get("own_domains", [])}


def party_for(email: str) -> str | None:
    """Resolve an email to a party node in parties/, so notes link a person and not a string."""
    parties = ROOT / "parties"
    if not parties.exists():
        return None
    local = email.split("@")[0].replace(".", "-").lower()
    for p in parties.rglob("*.md"):
        if p.name in ("README.md", "_template.md"):
            continue
        if p.stem == local:
            return p.stem
        try:
            head = p.read_text(errors="ignore")[:1500]
        except OSError:
            continue
        if email.lower() in head.lower():
            return p.stem
    return None


def load_terms(scope: str):
    """[(compiled_pattern, canonical)] for the global glossary section plus one scope's."""
    sys.path.insert(0, str(TOOLS / "fathom-connector"))
    try:
        from annotate import parse_glossary, build_patterns, GLOSSARY
    except Exception:
        return []
    sections = parse_glossary(GLOSSARY)
    terms = dict(sections.get("global", {}))
    terms.update(sections.get(scope, {}))
    return [(pat, canon) for pat, _heard, canon in build_patterns(terms)]


def slugify(s: str, default: str = "untitled", limit: int = 60) -> str:
    s = re.sub(r"[^\w\s-]", "", (s or default).lower())
    s = re.sub(r"[\s_]+", "-", s).strip("-")
    return (s or default)[:limit]


def _get(dotted: str):
    cur = CFG
    for part in dotted.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


if __name__ == "__main__":
    # Small CLI so shell scripts read the same config as the Python tools.
    #   intake_common.py root | ns <scope> | get <dotted.key> | scopes | meetings
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "root":
        print(ROOT)
    elif cmd == "ns":
        print(namespace_for(sys.argv[2]))
    elif cmd == "scopes":
        print("\n".join(scopes()))
    elif cmd == "meetings":
        print(Path(os.environ.get("WISPR_MEETINGS_DIR") or CFG["wispr"].get("meetings_dir") or "").expanduser())
    elif cmd == "get":
        v = _get(sys.argv[2])
        print("" if v is None else ("true" if v is True else "false" if v is False else v))
    else:
        print("usage: intake_common.py root | ns <scope> | scopes | meetings | get <dotted.key>", file=sys.stderr)
        sys.exit(2)
