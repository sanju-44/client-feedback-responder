#!/usr/bin/env bash
# Runs on every message. Its output is added to Claude's context next to the message,
# so the workflow and the right skill are in view even in long sessions.
set -euo pipefail

prompt=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("prompt","").lower())' 2>/dev/null || true)

echo "group-support-bot workflow: understand and search for reusable code, plan and wait for approval, acceptance criteria and test cases, code, unit and integration tests, make check and make sonar, Postman test. Principles: KISS, DRY, no bloat, reuse before create. Ask when anything is unclear. Rules: CLAUDE.md."

skill=""
case "$prompt" in
  *migration*|*"new table"*|*column*|*index*|*alembic*) skill="add-migration" ;;
  *"mcp tool"*|*"new tool"*|*"add a tool"*|*"data tool"*) skill="add-mcp-tool" ;;
  *endpoint*|*route*|*"api call"*|*"/v1/"*) skill="add-api-endpoint" ;;
  *implement*|*feature*|*fix*|*bug*|*build*|*add*|*change*) skill="implement-change" ;;
esac

if [ -n "$skill" ]; then
  echo "This request matches the skill: $skill (.claude/skills/$skill/SKILL.md)."
fi
