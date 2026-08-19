#!/usr/bin/env bash
# m3llm E2E evidence parser for autonomous-dev-team
# $1 = log file path. PR_HEAD_SHA exported in env.
# Emits markdown to stdout, MUST end with the SHA-bound marker.
set -uo pipefail

LOG="${1:-/dev/null}"
SHA="${PR_HEAD_SHA:-unknown}"

echo "## E2E Verify Evidence (m3llm)"
echo ""
echo "**PR HEAD SHA:** \`${SHA}\`"
echo ""
echo "### Verify log"
echo ""
echo '```'
if [ -f "$LOG" ]; then
    tail -n 50 "$LOG"
else
    echo "(no log file at $LOG)"
fi
echo '```'
echo ""
echo "<!-- e2e-evidence: complete sha=\"${SHA}\" -->"
