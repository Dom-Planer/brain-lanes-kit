#!/bin/bash
# kc.sh: a small secret store on the macOS Keychain. Nothing to install.
#   bash extras/secrets/kc.sh save NAME      you type or paste the value once (hidden), stored in your login Keychain
#   bash extras/secrets/kc.sh list           names only, never values
#   bash extras/secrets/kc.sh run NAME[=ENVVAR] [NAME2[=ENVVAR2]] -- command args...
#                                            runs the command with the secret(s) as environment variables for that one
#                                            command; any appearance of the value in the output is replaced by <concealed>
# Values never go in a file, in argv, or in shell history. Agents use `run`; you use `save`.
set -u
SERVICE_PREFIX="brain-secret:"
ACCOUNT="${USER:-user}"

usage() { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
[ $# -ge 1 ] || usage
cmd="$1"; shift

case "$cmd" in
  save)
    [ $# -eq 1 ] || usage
    name="$1"
    case "$name" in *[!A-Za-z0-9_]*|"") echo "NAME may use letters, digits and _ only" >&2; exit 2;; esac
    if [ ! -t 0 ]; then
      echo "Run this yourself in a terminal (it asks for the value, hidden). An agent must never see the value." >&2
      exit 3
    fi
    # No value on the command line: `security` prompts for it on the terminal, hidden, and asks twice.
    security add-generic-password -U -a "$ACCOUNT" -s "$SERVICE_PREFIX$name" -w \
      -j "saved by extras/secrets/kc.sh on $(date +%F)" && echo "saved: $name"
    ;;
  list)
    security dump-keychain 2>/dev/null | grep -o "\"$SERVICE_PREFIX[A-Za-z0-9_]*\"" | tr -d '"' | sed "s/^$SERVICE_PREFIX//" | sort -u
    ;;
  run)
    pairs=()
    while [ $# -gt 0 ] && [ "$1" != "--" ]; do pairs+=("$1"); shift; done
    [ "${1:-}" = "--" ] || usage
    shift
    [ $# -ge 1 ] || usage
    values=()
    for p in "${pairs[@]}"; do
      name="${p%%=*}"; var="${p#*=}"; [ "$var" = "$p" ] && var="$name"
      val="$(security find-generic-password -a "$ACCOUNT" -s "$SERVICE_PREFIX$name" -w 2>/dev/null)" || { echo "no secret named $name (save it first: bash extras/secrets/kc.sh save $name)" >&2; exit 4; }
      export "$var=$val"
      values+=("$val")
    done
    out="$("$@" 2>&1)"; rc=$?
    for v in "${values[@]}"; do
      [ -n "$v" ] || continue
      esc="$(printf '%s' "$v" | sed -e 's/[][\.*^$/]/\\&/g')"
      out="$(printf '%s' "$out" | sed "s/$esc/<concealed>/g")"
    done
    printf '%s\n' "$out"
    exit $rc
    ;;
  *) usage;;
esac
