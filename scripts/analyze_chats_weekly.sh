#!/usr/bin/env bash
# Weekly m3llm chat analysis → GitHub issue via opencode headless.
# Intended to be run by crontab every Monday at 03:00.
#
# Extracts all user chats updated in the last 7 days (excluding internal +
# developer accounts), asks opencode (headless) to analyze them and open a
# GitHub issue assigned to @baderdean, comparing with the previous report.
# Fetched chat data + opencode session are deleted afterwards (privacy).
set -euo pipefail

REPO_DIR="/home/badreddine/Projects/ankaboot-source/m3llm"
export PATH="/home/badreddine/.opencode/bin:/home/linuxbrew/.linuxbrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

# Date-stamped workdir so concurrent runs don't clobber each other.
WEEK=$(date -u +%Y%m%d)
WORKDIR="/tmp/m3llm-report-${WEEK}"

cd "$REPO_DIR"
exec python3 scripts/analyze_chats_report.py \
    --workdir "$WORKDIR" \
    --assignee baderdean
