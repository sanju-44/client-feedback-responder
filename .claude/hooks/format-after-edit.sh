#!/usr/bin/env bash
# Runs after Claude edits a file. Formats and auto-fixes Python files so style is never a review topic.
set -uo pipefail

file=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null)

case "$file" in
  *.py)
    if [ -f "$file" ]; then
      cd "$CLAUDE_PROJECT_DIR" || exit 0
      uv run --quiet ruff format --quiet "$file"
      uv run --quiet ruff check --fix --quiet "$file" || true
    fi
    ;;
esac
exit 0
