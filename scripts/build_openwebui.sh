#!/bin/bash
# Build a patched open-webui image from fork source + openweb-ui/ overrides.
# Usage: ./scripts/build_openwebui.sh
# Env: OPENWEBUI_SRC — clone destination (default: /tmp/open-webui-src)

set -euo pipefail

SRC="${OPENWEBUI_SRC:-/tmp/open-webui-src}"
UPSTREAM_REPO="https://github.com/open-webui/open-webui.git"
TAG="v0.9.6"

echo "=== Preparing open-webui source ${TAG} ==="

# Always start from a clean clone to avoid shallow repo/tag issues
if [ -d "$SRC" ]; then
  echo "Removing existing source: $SRC"
  rm -rf "$SRC"
fi

echo "Cloning open-webui ${TAG}"
git clone \
  --depth 1 \
  --branch "$TAG" \
  "$UPSTREAM_REPO" \
  "$SRC"

echo "=== Verifying checkout ==="
cd "$SRC"

CURRENT=$(git rev-parse HEAD)
echo "Checked out: $CURRENT"

git describe --tags --exact-match HEAD || {
  echo "ERROR: checkout is not on expected tag $TAG"
  exit 1
}

cd -

echo "=== Applying openweb-ui/ patches ==="
if [ -d "./openweb-ui" ] && [ "$(ls -A "./openweb-ui" 2>/dev/null)" ]; then
  cp -r ./openweb-ui/* "$SRC/"
  echo "Patches applied from openweb-ui/"
else
  echo "No patches found (openweb-ui/ missing or empty)"
fi

echo "=== Building Docker image ==="
docker build -t m3llm-prod-open-webui "$SRC"

echo "Done: m3llm-prod-open-webui built successfully"
