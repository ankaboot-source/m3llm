#!/bin/bash
# Build the patched open-webui image and restart only the open-webui service.
# Does NOT touch litellm, caddy, db, redis, or any other service.
# Usage: ./scripts/deploy_openwebui.sh
# Must be run from the repo root (~/m3llm-prod on the prod server).

set -euo pipefail

SKIP_BUILD="${SKIP_BUILD:-0}"

# Serialize concurrent deploys on the same host (infra down/up vs. service recreates).
LOCK_FILE="/tmp/m3llm-deploy.lock"
exec 9>"$LOCK_FILE"
flock -w 1800 9 || { echo "FATAL: could not acquire deploy lock after 30m" >&2; exit 1; }

if [ "$SKIP_BUILD" = "1" ]; then
  if docker image inspect m3llm-prod-open-webui:latest >/dev/null 2>&1; then
    echo "=== Skip-build requested and image exists; skipping build ==="
  else
    echo "=== Skip-build requested but image missing; building anyway ==="
    SKIP_BUILD=0
  fi
fi

if [ "$SKIP_BUILD" != "1" ]; then
  echo "=== Building patched open-webui image ==="
  bash scripts/build_openwebui.sh
fi

echo "=== Restarting open-webui service only ==="
# Recreate only the open-webui container; litellm/db/redis/caddy stay untouched.
docker compose up -d --no-deps --force-recreate open-webui

echo "=== Waiting for OpenWebUI health ==="
for i in {1..30}; do
  if docker compose ps open-webui | grep -q "healthy"; then
    echo "OpenWebUI is healthy."
    break
  fi
  echo "Waiting for OpenWebUI health ($i/30)..."
  sleep 5
done

echo "Done: open-webui deployed (m3llm-prod-open-webui:latest)"