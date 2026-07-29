#!/bin/bash
# Build a patched open-webui image from fork source + openweb-ui/ overrides.
# Usage: ./scripts/build_openwebui.sh
# Env: OPENWEBUI_SRC — clone destination (default: /tmp/open-webui-src)

set -euo pipefail

SRC="${OPENWEBUI_SRC:-/tmp/open-webui-src}"
UPSTREAM_REPO="https://github.com/open-webui/open-webui.git"
TAG="v0.11.0"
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

# Patch package.json to skip Pyodide download during build.
# v0.11.0 added `npm run pyodide:fetch` as a build prerequisite that downloads
# Pyodide + 18 Python packages from Fastly CDN (cdn.jsdelivr.net). The build
# server can't reach the CDN (ETIMEDOUT/ENETUNREACH on IPv4 and IPv6). m3llm
# doesn't use the in-browser code interpreter, so we skip the download and let
# vite build proceed directly. The code interpreter UI will fail at runtime if
# a user tries to run Python in a code block, but the main chat UI is unaffected.
PACKAGE_JSON="$SRC/package.json"
if grep -q '"build": "npm run pyodide:fetch && vite build"' "$PACKAGE_JSON"; then
  sed -i 's#"build": "npm run pyodide:fetch && vite build"#"build": "vite build"#' "$PACKAGE_JSON"
  echo "  Skipped Pyodide download in build script (m3llm doesn't use code interpreter)"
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
  sed -i 's#const isSameOrigin = event.origin === window.origin;#const isSameOrigin = event.origin === window.origin || event.origin === "null";#' "$CHAT_SVELTE"
  echo "  Patched Chat.svelte onMessageHandler to trust opaque-origin (srcdoc) iframes"
  # Bust the Docker frontend-build cache: any change to this sentinel file
  # invalidates the `COPY . .` layer, forcing `npm run build` to re-run and
  # compile the patched Chat.svelte into the JS bundle. Without this, Docker
  # reuses the cached frontend layer from a previous (unpatched) build.
  date -u +"%Y-%m-%dT%H:%M:%SZ" > "$SRC/.patch-sentinel"
else
  echo "  WARNING: Chat.svelte isSameOrigin pattern not found — patch skipped!"
fi

# Patch config.py: expose faster-whisper performance knobs (beam_size, cpu_threads,
# num_workers) as env vars. Upstream hardcodes beam_size=5 and uses faster-whisper
# defaults for cpu_threads/num_workers, which is slow on CPU. Adding 3 env vars
# lets us tune STT speed without forking the repo.
CONFIG_PY="$SRC/backend/open_webui/config.py"
if grep -q "WHISPER_LANGUAGE = os.getenv" "$CONFIG_PY" && ! grep -q "WHISPER_BEAM_SIZE" "$CONFIG_PY"; then
  sed -i '/^WHISPER_LANGUAGE = os.getenv/a WHISPER_BEAM_SIZE = int(os.getenv('"'"'WHISPER_BEAM_SIZE'"'"', '"'"'5'"'"'))\nWHISPER_CPU_THREADS = int(os.getenv('"'"'WHISPER_CPU_THREADS'"'"', '"'"'0'"'"') or '"'"'0'"'"')\nWHISPER_NUM_WORKERS = int(os.getenv('"'"'WHISPER_NUM_WORKERS'"'"', '"'"'1'"'"') or '"'"'1'"'"')' "$CONFIG_PY"
  echo "  Added WHISPER_BEAM_SIZE, WHISPER_CPU_THREADS, WHISPER_NUM_WORKERS to config.py"
else
  echo "  WARNING: config.py WHISPER_LANGUAGE pattern not found or WHISPER_BEAM_SIZE already exists — patch skipped!"
fi

# Patch audio.py: import the 3 new WHISPER_* config vars, pass cpu_threads /
# num_workers to WhisperModel(), and replace hardcoded beam_size=5 with
# WHISPER_BEAM_SIZE so it can be tuned via env var.
AUDIO_PY="$SRC/backend/open_webui/routers/audio.py"
if grep -q "^    WHISPER_VAD_FILTER,$" "$AUDIO_PY" && ! grep -q "WHISPER_BEAM_SIZE," "$AUDIO_PY"; then
  sed -i '/^    WHISPER_VAD_FILTER,$/a\    WHISPER_BEAM_SIZE,\n    WHISPER_CPU_THREADS,\n    WHISPER_NUM_WORKERS,' "$AUDIO_PY"
  echo "  Added WHISPER_BEAM_SIZE, WHISPER_CPU_THREADS, WHISPER_NUM_WORKERS imports to audio.py"
else
  echo "  WARNING: audio.py WHISPER_VAD_FILTER import pattern not found or WHISPER_BEAM_SIZE already imported — patch skipped!"
fi
if grep -q "'local_files_only': not auto_update," "$AUDIO_PY" && ! grep -q "'cpu_threads': WHISPER_CPU_THREADS," "$AUDIO_PY"; then
  sed -i "/'local_files_only': not auto_update,/a\\            'cpu_threads': WHISPER_CPU_THREADS,\n            'num_workers': WHISPER_NUM_WORKERS," "$AUDIO_PY"
  echo "  Added cpu_threads and num_workers to WhisperModel() kwargs"
else
  echo "  WARNING: audio.py local_files_only pattern not found or cpu_threads already present — patch skipped!"
fi
if grep -q "beam_size=5," "$AUDIO_PY"; then
  sed -i 's/beam_size=5,/beam_size=WHISPER_BEAM_SIZE,/' "$AUDIO_PY"
  echo "  Replaced hardcoded beam_size=5 with WHISPER_BEAM_SIZE env var"
else
  echo "  WARNING: audio.py beam_size=5 pattern not found — patch skipped!"
fi

# Patch headers.py: guard user.name / user.email with getattr() in
# include_user_info_headers(). Upstream v0.11.0 builtin tools
# (query_knowledge_files, query_knowledge_bases) construct a minimal
# UserModel via `UserModel.model_construct(id=..., role=...)` without
# setting name/email, then pass it to the embedding function. With an
# external embedding engine (RAG_EMBEDDING_ENGINE=openai/ollama/azure_openai)
# AND ENABLE_FORWARD_USER_INFO_HEADERS=True, the embedding path calls
# include_user_info_headers() which accesses user.name.strip() / user.email.strip()
# → AttributeError: 'UserModel' object has no attribute 'name'. Guarding with
# getattr(user, 'name', '') / getattr(user, 'email', '') protects ALL callers
# (not just the two known builtin tools) and is a minimal, version-stable diff.
# See upstream discussion #26676 (no issue/PR filed yet as of v0.11.0).
HEADERS_PY="$SRC/backend/open_webui/utils/headers.py"
if grep -q "FORWARD_USER_INFO_HEADER_USER_NAME: quote(user.name.strip()" "$HEADERS_PY" && ! grep -q "getattr(user, 'name'" "$HEADERS_PY"; then
  sed -i "s#FORWARD_USER_INFO_HEADER_USER_NAME: quote(user.name.strip(), safe=' ')#FORWARD_USER_INFO_HEADER_USER_NAME: quote(getattr(user, 'name', '').strip(), safe=' ')#" "$HEADERS_PY"
  sed -i "s#FORWARD_USER_INFO_HEADER_USER_EMAIL: user.email.strip(),#FORWARD_USER_INFO_HEADER_USER_EMAIL: getattr(user, 'email', '').strip(),#" "$HEADERS_PY"
  echo "  Guarded user.name/user.email with getattr in headers.py include_user_info_headers"
else
  echo "  WARNING: headers.py user.name.strip() pattern not found or getattr guard already present — patch skipped!"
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
