#!/bin/bash
# Build a patched open-webui image from fork source + openweb-ui/ overrides.
# Usage: ./scripts/build_openwebui.sh
# Env: OPENWEBUI_SRC — clone destination (default: /tmp/open-webui-src)

set -euo pipefail

SRC="${OPENWEBUI_SRC:-/tmp/open-webui-src}"
FORK_REPO="https://github.com/ankaboot-source/open-webui.git"
BRANCH="main"

echo "=== Cloning/updating open-webui fork ==="
if [ ! -d "$SRC" ]; then
  git clone --depth 1 --branch "$BRANCH" "$FORK_REPO" "$SRC"
else
  cd "$SRC"
  git fetch origin "$BRANCH" --depth 1
  git reset --hard "origin/$BRANCH"
  cd -
fi

echo "=== Applying openweb-ui/ patches ==="
if [ -d "./openweb-ui" ] && [ "$(ls -A "./openweb-ui" 2>/dev/null)" ]; then
  cp -r ./openweb-ui/* "$SRC/"
  echo "  Patches applied from openweb-ui/"
else
  echo "  No patches found (openweb-ui/ is missing or empty)"
fi

echo "=== Building Docker image ==="
docker build -t m3llm-prod-open-webui "$SRC"
echo "Done: m3llm-prod-open-webui built successfully"
