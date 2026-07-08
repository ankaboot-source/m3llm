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

# Strip upstream branding enforcement: env.py appends " (Open WebUI)" to any
# custom WEBUI_NAME. Remove the two lines so WEBUI_NAME stays as configured.
ENV_PY="$SRC/backend/open_webui/env.py"
if grep -q "WEBUI_NAME += ' (Open WebUI)'" "$ENV_PY"; then
  sed -i "/if WEBUI_NAME != 'Open WebUI':/d" "$ENV_PY"
  sed -i "/    WEBUI_NAME += ' (Open WebUI)'/d" "$ENV_PY"
  echo "  Stripped (Open WebUI) branding suffix from env.py"
fi

# Replace the pre-hydration static title placeholder so the browser tab shows
# "m3llm" before SSR hydrates, not the upstream "Open WebUI" default.
APP_HTML="$SRC/src/app.html"
if grep -q "<title>Open WebUI</title>" "$APP_HTML"; then
  sed -i "s|<title>Open WebUI</title>|<title>m3llm</title>|" "$APP_HTML"
  echo "  Replaced pre-hydration title with m3llm"
fi

# Patch Chat.svelte onMessageHandler: trust opaque-origin ("null") iframes so
# sandboxed srcdoc tool-result iframes (e.g. flashcards) can postMessage prompt
# submissions to the parent chat. Upstream v0.10.2 silently drops ALL prompt-type
# messages from cross-origin iframes unless the user enabled
# iframeSandboxAllowSameOrigin. But OWUI's own tool-result iframes are loaded via
# srcdoc with sandbox="allow-scripts allow-popups allow-downloads" (no
# allow-same-origin), giving them an opaque origin ("null"). These are created by
# OWUI itself, not external attackers (GHSA-3vv5-8xxp-4f55 is about window.open()
# from external pages, which have real origins). Treating "null" as trusted is
# safe and restores the Rich UI postMessage bridge for the default sandbox.
CHAT_SVELTE="$SRC/src/lib/components/chat/Chat.svelte"
if grep -q "const isSameOrigin = event.origin === window.origin;" "$CHAT_SVELTE"; then
  sed -i 's|const isSameOrigin = event.origin === window.origin;|const isSameOrigin = event.origin === window.origin || event.origin === "null";|' "$CHAT_SVELTE"
  echo "  Patched Chat.svelte onMessageHandler to trust opaque-origin (srcdoc) iframes"
  # Bust the Docker frontend-build cache: any change to this sentinel file
  # invalidates the `COPY . .` layer, forcing `npm run build` to re-run and
  # compile the patched Chat.svelte into the JS bundle. Without this, Docker
  # reuses the cached frontend layer from a previous (unpatched) build.
  date -u +"%Y-%m-%dT%H:%M:%SZ" > "$SRC/.patch-sentinel"
else
  echo "  WARNING: Chat.svelte isSameOrigin pattern not found — patch skipped!"
fi

# --no-cache-filter=build forces only the frontend build stage to rebuild,
# avoiding a full cache bust (backend layers stay cached).
docker build --network=host --no-cache-filter=build -t m3llm-prod-open-webui "$SRC"

# Pre-install pdfitdown (Rust-compiled PyO3 wheel, 32MB) into the image so
# OpenWebUI doesn't need to pip-install it at runtime (which can timeout or
# fail silently in the container). pdfitdown is required by the docx2pdf
# plugin. We build a thin layer on top of the base image.
echo "=== Pre-installing pdfitdown (docx2pdf dependency) ==="
cat > /tmp/Dockerfile.pdfitdown <<'EOF'
FROM m3llm-prod-open-webui
# pdfitdown (Typst/office2pdf engine) needs system fonts to render text
# in the generated PDF. The base image (python:3.11-slim-bookworm) ships
# no font packages, so:
# - fonts-noto-color-emoji: emoji glyphs (otherwise tofu/missing)
# - fonts-dejavu: DejaVu Sans includes Arabic/RTL glyphs needed for
#   Arabic CVs and cover letters converted via docx2pdf.
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-noto-color-emoji fonts-dejavu \
 && rm -rf /var/lib/apt/lists/* \
 && fc-cache -f
RUN pip install --no-cache-dir pdfitdown
EOF
docker build --network=host -t m3llm-prod-open-webui -f /tmp/Dockerfile.pdfitdown /tmp
rm -f /tmp/Dockerfile.pdfitdown
echo "  pdfitdown pre-installed"

echo "Done: m3llm-prod-open-webui built successfully"
