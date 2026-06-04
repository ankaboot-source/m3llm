#!/bin/bash
#
# sync_openwebui.sh — Hot-patch files from openweb-ui/ into the running OpenWebUI container
#
# For persistent overrides that survive rebuilds, use the Dockerfile.openwebui approach:
#   docker build -t m3llm/fork-base https://github.com/ankaboot-source/open-webui.git#main
#   docker compose build open-webui
#   docker compose up -d
#
# This script is for quick iteration / hot-patching without a full rebuild.
#
# Usage: ./scripts/sync_openwebui.sh
#
# Files in openweb-ui/ mirror the fork's repo structure.
#   openweb-ui/backend/main.py  →  /app/backend/main.py  (in container)
#   openweb-ui/static/foo.png   →  /app/static/foo.png   (in container)
#
# Environment variables:
#   OPENWEBUI_SRC        — source directory (default: ./openweb-ui)
#   OPENWEBUI_CONTAINER  — container name  (default: m3llm-prod)

set -euo pipefail

OPENWEBUI_SRC="${OPENWEBUI_SRC:-./openweb-ui}"
CONTAINER="${OPENWEBUI_CONTAINER:-m3llm-prod}"
CONTAINER_ROOT="/app"

if [ ! -d "$OPENWEBUI_SRC" ]; then
  echo "Error: Source directory '$OPENWEBUI_SRC' not found."
  echo "Create it and place files mirroring the fork's repo structure."
  echo "Example: openweb-ui/backend/main.py → /app/backend/main.py"
  exit 1
fi

if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER}$"; then
  echo "Error: Container '$CONTAINER' is not running."
  exit 1
fi

count=0
while IFS= read -r -d '' file; do
  rel_path="${file#$OPENWEBUI_SRC/}"
  target_path="$CONTAINER_ROOT/$rel_path"
  target_dir=$(dirname "$target_path")

  echo "  Syncing: $rel_path"
  docker exec "$CONTAINER" mkdir -p "$target_dir" 2>/dev/null
  docker cp "$file" "$CONTAINER:$target_path"
  ((count++))
done < <(find "$OPENWEBUI_SRC" -type f -print0)

echo "Synced $count file(s). Restarting container..."
docker restart "$CONTAINER"
echo "Done."
