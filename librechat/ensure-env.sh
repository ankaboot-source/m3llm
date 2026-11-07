#!/usr/bin/env bash
# ============================================================================
# Idempotently bootstrap the LibreChat secrets into the repo-root .env on the
# prod server. Values come from the CI environment (appleboy `envs:`) and are
# NEVER printed.
#
# Why: scripts/generate_env.sh rewrites .env from scratch on every infra
# deploy, but only with the secrets deploy.yml injects. Until the next infra
# deploy carries the LIBRECHAT_* secrets (it does — deploy.yml was updated in
# the same change), this script appends them so `deploy-librechat.yml` can run
# standalone. Existing values ALWAYS win: these keys encrypt stored credentials
# (CREDS_KEY/IV) and sign sessions (JWT_*) — rotating them silently would
# invalidate live data.
# ============================================================================
set -euo pipefail

cd "$(dirname "$0")/.."
ENV_FILE=".env"

if [ ! -f "$ENV_FILE" ]; then
  echo "FATAL: $ENV_FILE not found in $(pwd) — run scripts/generate_env.sh first" >&2
  exit 1
fi

VARS="LIBRECHAT_CREDS_KEY LIBRECHAT_CREDS_IV LIBRECHAT_JWT_SECRET LIBRECHAT_JWT_REFRESH_SECRET"

for var in $VARS; do
  val="${!var:-}"
  if [ -z "$val" ]; then
    echo "WARN: $var is empty in the environment — left untouched in .env"
    continue
  fi
  if grep -q "^${var}=" "$ENV_FILE"; then
    # Keep the existing value (stability beats freshness for crypto material).
    echo "$var already present — keeping existing value"
  else
    printf "%s='%s'\n" "$var" "$val" >> "$ENV_FILE"
    echo "$var added"
  fi
done

echo "ensure-env: done"
