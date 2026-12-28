#!/usr/bin/env bash
# Runs when Claude tries to finish. If code changed and `make check` fails, Claude is told
# why and keeps working. Analysis-only turns (no changed code) are not checked.
set -uo pipefail

input=$(cat)
already_continuing=$(printf '%s' "$input" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("stop_hook_active", False))' 2>/dev/null)

# Avoid an endless loop: block at most once in a row.
[ "$already_continuing" = "True" ] && exit 0

cd "$CLAUDE_PROJECT_DIR" || exit 0
changed=$(git status --porcelain -- src tests migrations evaluation 2>/dev/null)
[ -z "$changed" ] && exit 0

if ! output=$(make check 2>&1); then
  {
    echo "make check failed. Fix these before saying the work is done:"
    printf '%s\n' "$output" | tail -40
  } >&2
  exit 2
fi
exit 0
