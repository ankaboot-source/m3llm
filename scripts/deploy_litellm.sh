#!/bin/bash
# Build the patched LiteLLM image and restart only the litellm service.
# Does NOT touch open-webui, caddy, db, redis, or any other service.
# Usage: ./scripts/deploy_litellm.sh
# Must be run from the repo root (~/m3llm-prod on the prod server).

set -euo pipefail

# Serialize concurrent deploys on the same host (infra down/up vs. service recreates).
LOCK_FILE="/tmp/m3llm-deploy.lock"
exec 9>"$LOCK_FILE"
flock -w 1800 9 || { echo "FATAL: could not acquire deploy lock after 30m" >&2; exit 1; }

LITELLM_TAG="v1.83.10-stable"
LITELLM_IMAGE="litellm:1.83.10-patched"
LITELLM_SRC="/tmp/litellm-src"

echo "=== Building patched LiteLLM image (${LITELLM_TAG}) ==="

if [ ! -d "$LITELLM_SRC" ]; then
  git clone --depth 1 --branch "$LITELLM_TAG" https://github.com/BerriAI/litellm.git "$LITELLM_SRC"
else
  cd "$LITELLM_SRC" && git fetch origin tag "$LITELLM_TAG" --depth 1 && git reset --hard "$LITELLM_TAG" && cd -
fi

cp "$(pwd)/litellm/fixes/transformation.py" "$LITELLM_SRC/litellm/llms/openrouter/image_generation/transformation.py"
cp "$(pwd)/litellm/fixes/streaming_handler.py" "$LITELLM_SRC/litellm/litellm_core_utils/streaming_handler.py"

# Patch reset_budget_job.py: Prisma rejects {"not": None} on Json? fields.
# The "if not raw: continue" check already filters null budget_limits in Python.
sed -i '/where={"budget_limits": {"not": None}}/d' \
  "$LITELLM_SRC/litellm/proxy/common_utils/reset_budget_job.py"

docker build -t "$LITELLM_IMAGE" "$LITELLM_SRC"

echo "=== Restarting litellm service only ==="
# Recreate only the litellm container; db/redis/caddy/open-webui stay untouched.
docker compose up -d --no-deps --force-recreate litellm

echo "=== Waiting for LiteLLM readiness ==="
for i in {1..12}; do
  if curl -s http://localhost:4000/health/readiness > /dev/null; then
    echo "LiteLLM is ready."
    break
  fi
  echo "Waiting for LiteLLM readiness ($i/12)..."
  sleep 5
done

echo "=== Syncing LiteLLM budgets ==="
docker compose cp scripts/sync_budgets.py litellm:/app/sync_budgets.py
docker compose exec -T -e LITELLM_CONFIG_PATH=/app/config.yaml litellm python3 /app/sync_budgets.py

echo "Done: LiteLLM deployed (${LITELLM_IMAGE})"