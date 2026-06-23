#!/usr/bin/env bash
# verify_kb_link.sh — Check that m3llm has knowledge bases linked in OWUI cache.
# Usage: WEBUI_ADMIN_EMAIL=... WEBUI_ADMIN_PASSWORD=... bash scripts/verify_kb_link.sh [OWUI_URL]
#
# Exit codes:
#   0 = KB linked (or m3llm not found, which is non-fatal)
#   1 = m3llm found but NO knowledge linked
#   2 = Could not authenticate (skipped)

set -euo pipefail

OWUI_URL="${1:-http://localhost:8080}"
ADMIN_EMAIL="${WEBUI_ADMIN_EMAIL:?}"
ADMIN_PASS="${WEBUI_ADMIN_PASSWORD:?}"

# Authenticate
AUTH_TOKEN=$(curl -sf -X POST "$OWUI_URL/api/v1/auths/signin" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$ADMIN_EMAIL\",\"password\":\"$ADMIN_PASS\"}" \
  | python3 -c "import sys,json; print(json.load(sys.stdin).get('token',''))" 2>/dev/null || true)

if [ -z "$AUTH_TOKEN" ]; then
  echo "[KB verify] SKIP: Could not authenticate to $OWUI_URL"
  exit 2
fi

# Force-refresh the in-memory MODELS cache
curl -sf -H "Authorization: Bearer $AUTH_TOKEN" \
  "$OWUI_URL/api/v1/models?refresh=true" > /dev/null 2>&1 || true
sleep 2

# Check m3llm model has knowledge linked
KB_CHECK=$(curl -sf -H "Authorization: Bearer $AUTH_TOKEN" \
  "$OWUI_URL/api/v1/models/list" 2>/dev/null \
  | python3 -c "
import sys, json
models = json.load(sys.stdin)
items = models.get('items', models) if isinstance(models, dict) else models
for m in (items if isinstance(items, list) else []):
    if m.get('id') == 'm3llm':
        kb = (m.get('meta') or {}).get('knowledge') or []
        if not kb:
            print('FAIL: m3llm has NO knowledge linked')
            sys.exit(0)
        bad = [k for k in kb if k.get('type') != 'collection']
        if bad:
            print(f'FAIL: {len(bad)} KB(s) with wrong type (expected "collection"): {bad}')
        else:
            print(f'OK: {len(kb)} KB(s) linked with type=collection')
        sys.exit(0)
print('NOTFOUND: m3llm model not found in model list')
" 2>/dev/null || true)

echo "[KB verify] $KB_CHECK"

if echo "$KB_CHECK" | grep -q "^FAIL"; then
  echo "[KB verify] WARNING: knowledge tools will fail in chat."
  echo "[KB verify] Fix: re-run sync or restart open-webui container."
  exit 1
fi

exit 0
