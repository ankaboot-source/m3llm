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

echo "=== Applying runtime patches ==="
python3 <<'PYEOF'
import pathlib, sys
src = pathlib.Path("$SRC")
main_py = src / "backend" / "open_webui" / "main.py"
if not main_py.exists():
    print("ERROR: main.py not found", file=sys.stderr)
    sys.exit(1)

content = main_py.read_text()

# Avoid double-patching
if "m3llm patch: Force RAG embedding config from env" in content:
    print("RAG patch already present, skipping.")
else:
    marker = "app.state.config.RAG_OPENAI_API_KEY = RAG_OPENAI_API_KEY"
    if marker not in content:
        print("ERROR: patch marker not found in main.py", file=sys.stderr)
        sys.exit(1)

    patch_block = '''\n# m3llm patch: Force RAG embedding config from env vars to override stale DB values\nimport os as _os_m3llm\n_rag_url = _os_m3llm.environ.get("RAG_OPENAI_API_BASE_URL", "")\n_rag_key = _os_m3llm.environ.get("RAG_OPENAI_API_KEY", "")\nif _rag_url:\n    app.state.config.RAG_OPENAI_API_BASE_URL.value = _rag_url\nif _rag_key:\n    app.state.config.RAG_OPENAI_API_KEY.value = _rag_key\n'''

    content = content.replace(marker, marker + patch_block)
    main_py.write_text(content)
    print("RAG env-override patch applied.")
PYEOF

echo "=== Building Docker image ==="
docker build -t m3llm-prod-open-webui "$SRC"
echo "Done: m3llm-prod-open-webui built successfully"
