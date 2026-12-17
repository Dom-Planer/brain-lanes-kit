#!/usr/bin/env python3
"""Deterministic scope classification for the Infinite Intake connectors.

A scope is a label such as "work" or "personal" (defined in config under "scopes"). Each scope
can list email domains and content hints. A meeting or thread is classified by, in order:

  1. an invitee or sender domain that a scope claims (your own domains never decide a scope)
  2. a content hint found in the title, the notes or the opening of the transcript
  3. the configured default_scope, at low confidence, so an operator can re-route it

The connectors file each capture under intake/sources/<source>/<scope>/. They never invent
a scope that is not in the config.
"""
from __future__ import annotations

import re
from typing import Any

from intake_common import default_scope, own_domains, scopes


def _has_hint(text: str, hint: str) -> bool:
    """Short alphanumeric hints match on word boundaries; longer hints match as substrings."""
    hint = hint.lower()
    if re.fullmatch(r"[a-z0-9]+", hint) and len(hint) <= 4:
        return bool(re.search(rf"\b{re.escape(hint)}\b", text))
    return hint in text


def domain_map() -> dict[str, str]:
    return {d.lower(): slug for slug, s in scopes().items() for d in s.get("domains", [])}


DOMAIN_TO_SCOPE = domain_map()


def _collect_emails(meeting: dict[str, Any]) -> list[str]:
    emails = [(i.get("email") or "").strip().lower() for i in meeting.get("invitees") or []]
    emails.append(((meeting.get("organizer") or {}).get("email") or "").strip().lower())
    return [e for e in emails if e]


def _compact_text(meeting, transcript, notes) -> str:
    parts = [meeting.get("name") or "", " ".join(_collect_emails(meeting))]
    if notes:
        parts.append(notes.get("markdownContent") or "")
    if transcript:
        for chunk in (transcript.get("data") or [])[:80]:
            parts += [chunk.get("speaker") or "", chunk.get("text") or ""]
    return re.sub(r"\s+", " ", "\n".join(p for p in parts if p)).strip().lower()


def scope_of(meeting: dict[str, Any], transcript: dict[str, Any] | None = None,
             notes: dict[str, Any] | None = None) -> tuple[str, float, str]:
    """Return (scope_slug, confidence, reason)."""
    own = own_domains()
    for email in _collect_emails(meeting):
        domain = email.split("@", 1)[-1] if "@" in email else ""
        if domain and domain not in own and domain in DOMAIN_TO_SCOPE:
            return DOMAIN_TO_SCOPE[domain], 0.92, f"Matched email domain {domain}."
    text = _compact_text(meeting, transcript, notes)
    for slug, s in scopes().items():
        for hint in s.get("hints", []):
            if _has_hint(text, hint):
                return slug, 0.78, f"Matched content hint '{hint}'."
    return default_scope(), 0.25, "No scope signal matched; filed to the default scope for routing."
