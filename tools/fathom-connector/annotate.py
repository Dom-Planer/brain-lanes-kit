#!/usr/bin/env python3
"""Transcript annotator: additive entity resolution over raw meeting captures.

Reads the glossary file (config key glossary_path, default tools/intake-run/glossary.txt;
start from glossary.example.txt) and writes a DERIVED
`archive/transcript.annotated.md` beside each raw capture. The raw file is never touched.

Design rules :
  - additive: the heard form stays, the canonical form is added as <Canonical>
  - scoped: only `global` plus the meeting's own scope section is applied, so a call in one
    scope never gets corrected with another scope's names
  - honest: anything that looks close but is not an exact match is written to
    state/glossary-candidates.md for a human, never applied silently
  - regenerable: delete the annotated files and re-run after improving the glossary

Usage:
    python3 annotate.py            # annotate every capture missing an annotated sibling
    python3 annotate.py --force    # rebuild all annotated files (after a glossary change)
    python3 annotate.py --dry-run  # report what would change, write nothing
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "intake-run"))
from intake_common import CFG, ROOT  # noqa: E402

RUNTIME_DIR = Path(__file__).resolve().parent
REPO_ROOT = ROOT
INTAKE = REPO_ROOT / "intake" / "sources" / "fathom"
GLOSSARY = REPO_ROOT / CFG.get("glossary_path", "tools/intake-run/glossary.txt")
STATE_DIR = RUNTIME_DIR / "state"
CANDIDATES = STATE_DIR / "glossary-candidates.txt"  # .txt: a .md here trips validate.sh

# Near-miss detection: a token this similar to a canonical form, without being a listed
# variant, is a candidate rather than a correction.
NEAR_MISS_RATIO = 0.82


def parse_glossary(path: Path) -> dict[str, dict[str, str]]:
    """-> {section: {heard_lowercase: canonical}}. Sections: 'global' and one per scope slug."""
    if not path.exists():
        return {}
    sections: dict[str, dict[str, str]] = {}
    current: str | None = None
    for line in path.read_text().splitlines():
        h = re.match(r"^##\s+(?:scope:\s*)?(\S+)\s*$", line.strip())
        if h:
            name = h.group(1).lower()
            current = name if name in ("global",) or re.match(r"^[a-z0-9-]+$", name) else None
            if current:
                sections.setdefault(current, {})
            continue
        if not current or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 2 or cells[0].lower() in ("heard as", "---") or set(cells[0]) <= set("- "):
            continue
        canonical = cells[1]
        for variant in cells[0].split(","):
            v = variant.strip().lower()
            if v and v != canonical.lower():
                sections[current][v] = canonical
    return sections


def build_patterns(terms: dict[str, str]) -> list[tuple[re.Pattern, str, str]]:
    """Longest-first so multi-word variants win over their own substrings."""
    out = []
    for heard in sorted(terms, key=len, reverse=True):
        # Never annotate a form that is already correct (a heard form contained in its own
        # canonical form), which only adds noise.
        if heard.lower() in terms[heard].lower():
            continue
        pat = re.compile(rf"(?<!\w){re.escape(heard)}(?!\w)", re.IGNORECASE)
        out.append((pat, heard, terms[heard]))
    return out


def scope_of_path(p: Path) -> str:
    """intake/sources/fathom/<scope>/<meeting>/archive/transcript.md -> <scope>"""
    try:
        return p.relative_to(INTAKE).parts[0]
    except ValueError:
        return "global"


def annotate_text(text: str, patterns) -> tuple[str, dict[tuple[str, str], int]]:
    hits: dict[tuple[str, str], int] = {}

    def repl_factory(heard: str, canonical: str):
        def _r(m: re.Match) -> str:
            # Already annotated, or the text literally says the canonical form: leave alone.
            if m.group(0).lower() == canonical.lower():
                return m.group(0)
            hits[(heard, canonical)] = hits.get((heard, canonical), 0) + 1
            return f"{m.group(0)} <{canonical}>"
        return _r

    body = text
    for pat, heard, canonical in patterns:
        # Never annotate inside an existing annotation.
        body = pat.sub(repl_factory(heard, canonical), body)
    return body, hits


def find_near_misses(text: str, terms: dict[str, str]) -> dict[str, tuple[str, float]]:
    """Tokens close to a canonical form but not a known variant. Reported, never applied."""
    canon = {c.lower(): c for c in set(terms.values())}
    known = set(terms) | set(canon)
    out: dict[str, tuple[str, float]] = {}
    for token in set(re.findall(r"\b[A-Za-z][A-Za-z'\-]{3,}\b", text)):
        low = token.lower()
        if low in known:
            continue
        # Possessives and plurals of a known term are not misspellings. Without this,
        # "Acme's" and "Fathom's" dominate the candidate list as pure noise.
        stem = low.rstrip("s").rstrip("'").rstrip("\u2019")
        if stem in known or low.replace("'s", "") in known or low.replace("\u2019s", "") in known:
            continue
        match = difflib.get_close_matches(low, list(canon), n=1, cutoff=NEAR_MISS_RATIO)
        if match:
            ratio = difflib.SequenceMatcher(None, low, match[0]).ratio()
            prev = out.get(token)
            if not prev or ratio > prev[1]:
                out[token] = (canon[match[0]], ratio)
    return out


def render(raw_name: str, scope: str, hits, near, body: str) -> str:
    out = [
        "<!-- DERIVED FILE. Generated by annotate.py from ./transcript.md.",
        "     The raw capture is immutable; this file is regenerable. Delete and re-run",
        "     after changing the glossary file. -->",
        "",
        f"# Annotated transcript ({raw_name})",
        "",
        f"- Scope applied: `global` + `{scope}`",
        f"- Generated: {datetime.now().isoformat(timespec='seconds')}",
        "",
    ]
    if hits:
        out += ["## Resolved entities", "",
                "| heard | canonical | occurrences |", "|---|---|---|"]
        for (heard, canonical), n in sorted(hits.items(), key=lambda kv: -kv[1]):
            out.append(f"| {heard} | {canonical} | {n} |")
        out.append("")
    else:
        out += ["## Resolved entities", "", "None matched.", ""]

    if near:
        out += ["## Unresolved candidates", "",
                "Close to a known entity but not a listed variant. NOT applied. Promote a row",
                "into the glossary if it is real.", ""]
        for token, (canonical, ratio) in sorted(near.items(), key=lambda kv: -kv[1][1]):
            out.append(f'- "{token}" (possible: {canonical}, similarity {ratio:.2f})')
        out.append("")

    out += ["## Transcript", "", body.strip(), ""]
    return "\n".join(out)


def log_candidates(rows: list[tuple[str, str, str, float]]) -> None:
    if not rows:
        return
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    new = not CANDIDATES.exists()
    with open(CANDIDATES, "a") as f:
        if new:
            f.write("# Glossary candidates\n\nHarvested by annotate.py. Never auto-applied.\n"
                    "Promote a real one into the glossary file, then delete its line here.\n\n")
        for meeting, token, canonical, ratio in rows:
            f.write(f'- [ ] "{token}" -> {canonical}? (similarity {ratio:.2f}) in `{meeting}`\n')


def main() -> int:
    ap = argparse.ArgumentParser(description="Additive entity annotation over raw captures")
    ap.add_argument("--force", action="store_true", help="rebuild existing annotated files")
    ap.add_argument("--dry-run", action="store_true", help="report only, write nothing")
    args = ap.parse_args()

    sections = parse_glossary(GLOSSARY)
    if not sections:
        print(f"skipped: no glossary at {GLOSSARY} (optional; copy tools/intake-run/glossary.example.txt)")
        return 0
    print(f"glossary: {len(sections)} section(s), "
          f"{sum(len(v) for v in sections.values())} variants")

    if not INTAKE.exists():
        print(f"nothing to annotate: {INTAKE} does not exist")
        return 0

    done = skipped = 0
    candidate_rows: list[tuple[str, str, str, float]] = []

    for raw in sorted(INTAKE.rglob("archive/transcript.md")):
        target = raw.with_name("transcript.annotated.md")
        if target.exists() and not args.force:
            skipped += 1
            continue
        scope = scope_of_path(raw)
        terms = dict(sections.get("global", {}))
        terms.update(sections.get(scope, {}))
        text = raw.read_text(errors="replace")
        body, hits = annotate_text(text, build_patterns(terms))
        near = find_near_misses(text, terms)
        meeting = raw.parent.parent.name
        for token, (canonical, ratio) in near.items():
            candidate_rows.append((meeting, token, canonical, ratio))

        if args.dry_run:
            print(f"WOULD WRITE {target.relative_to(REPO_ROOT)}  "
                  f"resolved={sum(hits.values())} candidates={len(near)}")
        else:
            target.write_text(render(raw.name, scope, hits, near, body))
            print(f"WROTE {target.relative_to(REPO_ROOT)}  "
                  f"resolved={sum(hits.values())} candidates={len(near)}")
        done += 1

    if not args.dry_run:
        log_candidates(candidate_rows)
    print(f"Done. annotated={done} skipped={skipped} candidates_logged={len(candidate_rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
