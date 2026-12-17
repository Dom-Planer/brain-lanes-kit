#!/bin/bash
# Infinite Intake pipeline: one entrypoint for the scheduled cadence AND manual runs.
#
#   1. Fathom sync       new Fathom recordings -> intake/sources/fathom/<scope>/
#   2. Wispr file        new finished Wispr Flow calls -> intake/sources/live/<scope>/ (hold)
#   3. Resolve           Fathom beats Wispr: overlap >= 50% marks the Wispr stub covered_by
#   4. Atomize Fathom    un-atomized Fathom captures -> comms digests (research tier)
#   5. Atomize Wispr     only Wispr captures with no Fathom match, after their hold
#   E. Email             gws mailboxes in config, real conversations only -> digest
#   A. Agent work        session scribe sweep, then ledger Scopes lines -> agent notes
#   Q. Quality           weekly spot-check of 3 digests against their raw captures
#   H. Health            a notification if a source has not synced for 24h
#   6. Commit            what this run wrote, locally in this repo, never pushed
#
# Every source is optional. A source with no credentials or no app prints "skipped: ..."
# and the run continues; a failing step never stops the next one.
#
# Usage:
#   intake-run.sh                      scheduled run (no flags)
#   intake-run.sh --now                manual run: no waiting for threads or Wispr holds
#   intake-run.sh --now --expect-fathom   Fathom was on the call: Wispr waits for it
#   intake-run.sh --scope <scope>      label the newest Wispr call when the calendar cannot
#   intake-run.sh --only-scope <scope> digest only this scope's captures
#   intake-run.sh --dry-run            check every source and print what would run; writes
#                                      no captures, calls no model, commits nothing
#
# Environment: BRAIN_ROOT (default: this repo), INTAKE_CONFIG (default: config.json next to
# this script, else config.example.json), PYTHON (default: python3), FATHOM_API_KEY.

set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$(cd "$HERE/.." && pwd)"
PY="${PYTHON:-python3}"
COMMON="${HERE}/intake_common.py"
REPO="${BRAIN_ROOT:-$("$PY" "$COMMON" root)}"
export BRAIN_ROOT="$REPO"
STATE="${HERE}/state"
mkdir -p "$STATE"

NOW=0; EXPECT=0; SCOPE=""; DRY=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --now) NOW=1 ;;
    --expect-fathom) EXPECT=1 ;;
    --dry-run) DRY=1 ;;
    --scope) SCOPE="${2:?--scope needs a value}"; shift ;;
    --only-scope) export SCOPE_ONLY="${2:?--only-scope needs a value}"; shift ;;
    *) echo "unknown flag: $1"; exit 2 ;;
  esac
  shift
done

ts() { date -u +"%Y-%m-%dT%H:%M:%SZ"; }
step() { echo "[$(ts)] == $*"; }
mark() { [[ $DRY -eq 1 ]] || "$PY" "${HERE}/health.py" mark "$@"; }
FILTER='ATOMIZE|ok via|FAILED|NEEDS|No un-atomized|No captures|skipped|Queued|Done\. atomized|dry-run'
is_git() { git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1; }
dirty() { is_git && git -C "$REPO" status --porcelain -uall -- intake/sources knowledge sessions/active | cut -c4- | sort; }
BEFORE="$(dirty)"

[[ $DRY -eq 1 ]] && echo "DRY RUN: nothing is written, no model is called, nothing is committed."

step "1 Fathom sync"
if [[ -z "${FATHOM_API_KEY:-}" ]]; then
  echo "  skipped: no FATHOM_API_KEY"
else
  FARGS=(); [[ $DRY -eq 1 ]] && FARGS+=(--dry-run)
  OUT="$("$PY" "${TOOLS}/fathom-connector/sync.py" "${FARGS[@]+"${FARGS[@]}"}" 2>&1)"; echo "$OUT" | tail -3
  if echo "$OUT" | grep -q "Done \["; then mark fathom ok; else mark fathom fail "$(echo "$OUT" | tail -1)"; echo "  WARN: Fathom sync failed"; fi
fi

step "2 Wispr file"
if [[ $DRY -eq 1 ]]; then
  W="$("$PY" "${TOOLS}/live-transcript/wispr_bridge.py" status 2>&1 | head -1)"
  if [[ "$W" == skipped* ]]; then echo "  $W"; else echo "  Wispr Flow meetings folder found; finished calls would be filed"; fi
else
  if [[ -n "$SCOPE" ]]; then
    MEET="$("$PY" "$COMMON" meetings)"
    NEWEST="$(ls -t "$MEET" 2>/dev/null | head -1)"
    [[ -n "$NEWEST" ]] && { "$PY" "${TOOLS}/live-transcript/wispr_bridge.py" file --id "$NEWEST" --scope "$SCOPE" || echo "  WARN: Wispr file failed"; }
  fi
  "$PY" "${TOOLS}/live-transcript/wispr_bridge.py" file || echo "  WARN: Wispr file failed"
fi

step "3 Resolve (Fathom beats Wispr)"
if [[ $DRY -eq 1 ]]; then
  echo "  dry-run: not run"
else
  RFLAGS=()
  [[ $NOW -eq 1 ]] && RFLAGS+=(--now)
  [[ $EXPECT -eq 1 ]] && RFLAGS+=(--expect-fathom)
  "$PY" "${TOOLS}/live-transcript/wispr_bridge.py" resolve "${RFLAGS[@]+"${RFLAGS[@]}"}" || echo "  WARN: resolve failed"
fi

atomize() { # $1 = source, rest = extra env assignments
  local src="$1"; shift
  if [[ $DRY -eq 1 ]]; then
    env DRY_RUN=1 SOURCE="$src" "$@" /bin/bash "${TOOLS}/fathom-connector/atomize.sh" 2>&1 | grep -E "$FILTER" || true
  else
    env SOURCE="$src" "$@" /bin/bash "${TOOLS}/fathom-connector/atomize.sh" 2>&1 | grep -E "$FILTER" || true
  fi
}

step "4 Atomize Fathom"
atomize fathom
step "5 Atomize Wispr (no Fathom match)"
atomize live SKIP_ANNOTATE=1

step "E1 Email sync"
EFLAGS=(); [[ $NOW -eq 1 ]] && EFLAGS+=(--now); [[ $DRY -eq 1 ]] && EFLAGS+=(--dry-run)
OUT="$("$PY" "${TOOLS}/email-connector/sync.py" "${EFLAGS[@]+"${EFLAGS[@]}"}" 2>&1)"; echo "$OUT" | grep -E "captured|updated|Done|failed|skipped|WARN|WOULD" || true
if echo "$OUT" | grep -q "^.* Done\." && ! echo "$OUT" | grep -q "list failed"; then mark email ok
elif ! echo "$OUT" | grep -q "skipped"; then mark email fail "$(echo "$OUT" | grep -m1 failed)"; fi
step "E2 Digest email"
atomize email SKIP_ANNOTATE=1 MAX_FILES=15

step "A1 Session scribe sweep"
if [[ $DRY -eq 1 ]]; then
  echo "  dry-run: not run"
else
  "$PY" "${TOOLS}/session-scribe/scribe.py" --sweep || echo "  WARN: scribe sweep failed"
  step "A2 Ledger -> scope history"
  "$PY" "${TOOLS}/session-scribe/export.py" || echo "  WARN: export failed"
fi

step "Q Weekly digest spot-check (once per week)"
if [[ $DRY -eq 1 ]]; then echo "  dry-run: not run"; else "$PY" "${HERE}/quality.py" || echo "  WARN: quality check failed"; fi

step "H Health"
if [[ $DRY -eq 1 ]]; then echo "  dry-run: not run"; else
  "$PY" "${HERE}/health.py" check
  "$PY" "${HERE}/health.py" status --stale-only
fi

step "6 Commit this run's output"
if [[ $DRY -eq 1 ]]; then
  echo "  dry-run: nothing committed"
elif [[ "$("$PY" "$COMMON" get auto_commit)" != "true" ]] || ! is_git; then
  echo "  skipped: auto_commit is off or ${REPO} is not a git repo"
else
  NEW="$(comm -13 <(echo "$BEFORE") <(dirty) | grep -v '/INDEX\.md$' || true)"
  if [[ -n "$NEW" ]]; then
    N="$(echo "$NEW" | wc -l | tr -d ' ')"
    echo "$NEW" | while IFS= read -r f; do git -C "$REPO" add -- "$f"; done
    # Files already dirty before the run belong to someone else and are left alone.
    # shellcheck disable=SC2046
    ( cd "$REPO" && git commit -q -m "intake-run: ${N} file(s) from intake ($(ts))" -- $(echo "$NEW") ) \
      && echo "  committed ${N} file(s)" || echo "  WARN: commit failed"
  else
    echo "  nothing new"
  fi
fi

[[ $DRY -eq 1 ]] || echo "$(ts) run done (now=${NOW} expect_fathom=${EXPECT} scope=${SCOPE:-auto})" >> "${STATE}/runs.log"
step "done"
