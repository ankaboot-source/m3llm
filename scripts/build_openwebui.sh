#!/bin/bash
# Build a patched open-webui image from fork source + openweb-ui/ overrides.
# Usage: ./scripts/build_openwebui.sh
# Env: OPENWEBUI_SRC — clone destination (default: /tmp/open-webui-src)

set -euo pipefail

SRC="${OPENWEBUI_SRC:-/tmp/open-webui-src}"
UPSTREAM_REPO="https://github.com/open-webui/open-webui.git"
TAG="v0.9.6"
TAG_FILE="$SRC/.build-tag"

echo "=== Cloning/updating open-webui upstream ${TAG} ==="

if [ ! -d "$SRC/.git" ]; then
  echo "No existing repo, cloning fresh..."
  rm -rf "$SRC"
  git clone --depth 1 --branch "$TAG" "$UPSTREAM_REPO" "$SRC"
  echo "$TAG" > "$TAG_FILE"

else
  PREV_TAG="$(cat "$TAG_FILE" 2>/dev/null || echo "none")"

  if [ "$PREV_TAG" != "$TAG" ]; then
    echo "Tag changed: $PREV_TAG -> $TAG"
    rm -rf "$SRC"
    git clone --depth 1 --branch "$TAG" "$UPSTREAM_REPO" "$SRC"
    echo "$TAG" > "$TAG_FILE"
  else
    echo "Tag unchanged ($TAG), updating existing repo..."

    cd "$SRC"
    git fetch origin tag "$TAG" --depth 1
    git reset --hard "refs/tags/$TAG"
    cd -
  fi
fi

echo "=== Applying openweb-ui/ patches ==="
if [ -d "./open-webui" ] && [ "$(ls -A "./open-webui" 2>/dev/null)" ]; then
  cp -r ./open-webui/* "$SRC/"
  echo "  Patches applied from open-webui/"
else
  echo "  No patches found (open-webui/ is missing or empty)"
fi

echo "=== Building Docker image ==="
docker build -t m3llm-prod-open-webui "$SRC"

echo "Done: m3llm-prod-open-webui built successfully"
