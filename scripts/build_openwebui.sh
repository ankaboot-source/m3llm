#!/bin/bash
# Build a patched open-webui image from fork source + openweb-ui/ overrides.
# Usage: ./scripts/build_openwebui.sh
# Env: OPENWEBUI_SRC — clone destination (default: /tmp/open-webui-src)

set -euo pipefail

SRC="${OPENWEBUI_SRC:-/tmp/open-webui-src}"
UPSTREAM_REPO="https://github.com/open-webui/open-webui.git"
TAG="v0.10.2"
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
if [ -d "./openweb-ui" ] && [ "$(ls -A "./openweb-ui" 2>/dev/null)" ]; then
  cp -r ./openweb-ui/* "$SRC/"
  echo "  Patches applied from openweb-ui/"
else
  echo "  No patches found (openweb-ui/ is missing or empty)"
fi

echo "=== Applying M3LLM backend patches ==="
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/patch_openwebui_backend.py" "$SRC" || { echo "ERROR: backend patch failed"; exit 1; }

echo "=== Downloading OpenUI browser bundle ==="
OPENUI_DIR="$SRC/static/static/openui/dist"
mkdir -p "$OPENUI_DIR"
curl -sL -o "$OPENUI_DIR/openui-bundle.min.js" \
  "https://cdn.jsdelivr.net/npm/@openuidev/browser-bundle@latest/dist/openui-bundle.min.js"
curl -sL -o "$OPENUI_DIR/openui-styles.css" \
  "https://cdn.jsdelivr.net/npm/@openuidev/browser-bundle@latest/dist/openui-styles.css"
echo "  OpenUI bundle downloaded ($(du -sh "$OPENUI_DIR" | cut -f1))"

echo "=== Building Docker image ==="
# Patch the upstream Dockerfile to force IPv4-first DNS during npm build.
# Avoids ENETUNREACH on hosts without IPv6 (CDNs resolve to AAAA records first).
if grep -q "RUN npm run build" "$SRC/Dockerfile"; then
  sed -i '/RUN npm run build/i ENV NODE_OPTIONS=--dns-result-order=ipv4first' "$SRC/Dockerfile"
fi
docker build --network=host -t m3llm-prod-open-webui "$SRC"

echo "Done: m3llm-prod-open-webui built successfully"
