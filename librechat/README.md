# librechat/ — production pilot under https://m3llm.cafe/librechat

LibreChat side of the OpenWebUI→LibreChat migration (issue #244). The pilot
subset here was **validated end-to-end locally** against upstream main
`f4154b6` (≈ image `v0.8.9-rc1`): login, agents, MCP tool calls over
streamable-http, light/dark M3LLM charte, subpath deployment via
`DOMAIN_CLIENT` + strip-prefix proxy.

```mermaid
flowchart LR
    B[Browser] -->|"/librechat/*"| C[caddy-proxy<br/>handle_path strips prefix]
    C --> A[librechat-api :3080<br/>branded overlay image]
    A --> M[(librechat-mongodb)]
    A -->|streamable-http /mcp| T[m3llm-tools :8010]
    A -->|openAI-compatible| L[litellm :4000<br/>root stack]
    U[user-migrate<br/>profile: migrate] -.->|one-shot| M
    U -.->|reads| P[(OpenWebUI Postgres<br/>supabase_default)]
```

## Files

| File | Status | What it is |
|---|---|---|
| `docker-compose.librechat.yml` | **pilot-validated subset** | Separate compose project (`-p librechat`): `api` + `mongodb` + `m3llm-tools` + `user-migrate` (profile `migrate`). Joins the root stack's `m3llm-net` (runtime name auto-detected, `M3LLM_NET_NAME`) and `supabase_default`. |
| `Dockerfile.librechat` | validated anchors | Branding overlay on `ghcr.io/librechat-ai/librechat:v0.8.9-rc1`: charte assets over `client/dist/assets/` + `branding/patch-index.js` shell patch (fails the build if anchors move). |
| `librechat.yaml` | validated (theme/endpoint/MCP) | LiteLLM custom endpoint (`http://litellm:4000/v1`, model groups from `litellm/config-litellm.yaml`), `m3llm-tools` MCP entry, `allowedAddresses` SSRF exemption, full light/dark theme tokens, `socialLogins: [google]`. Deferred: agents tuning (P2.4), speech (P2.6), `openid` (P3.2). Volume-mounted → config changes need **no rebuild**. |
| `Dockerfile.m3llm-tools` | built by CI | python:3.14-slim + `pip install -e ".[tools,opt]"`; both entrypoints (`m3llm-mcp` serves :8010/mcp, `m3llmctl` for ops). |
| `branding/` | validated locally | `m3llm.css`, favicons, `logo.svg`, `patch-index.js` (deterministic `dist/index.html` surgery; relative hrefs only — `<base href>` is rewritten from `DOMAIN_CLIENT`). |
| `ensure-env.sh` | — | Idempotently bootstraps `LIBRECHAT_*` secrets into the root `.env` (existing values always win — they encrypt live data). |
| `migrate_users.py` | unit-tested offline | One-shot OpenWebUI(Postgres) → LibreChat(MongoDB) **account** migration (chats/knowledge are P3.x). Dry-run by default, idempotent (existing emails skipped), google-linked accounts get `provider: google` + `googleId: <sub>` so SSO lands on the migrated account; password accounts keep their bcrypt hash. |

## Deploy / operate

- **Deploy**: `.github/workflows/deploy-librechat.yml` — push to `main`
  touching `librechat/**`, `m3llm_tools/**`, `pyproject.toml` or
  `caddy/Caddyfile`, or manual dispatch. Takes `/tmp/m3llm-deploy.lock`
  (serialized with the infra deploy), builds, `up -d`, validates + reloads
  caddy in place (zero downtime), health-gates `/health` direct + public.
- **Route**: `caddy/Caddyfile` → `handle_path /librechat/*` (prefix
  stripped; the app serves static+routes root-only and rewrites `<base
  href>` from `DOMAIN_CLIENT=https://m3llm.cafe/librechat`).
- **Secrets**: `LIBRECHAT_CREDS_KEY` / `LIBRECHAT_CREDS_IV` /
  `LIBRECHAT_JWT_SECRET` / `LIBRECHAT_JWT_REFRESH_SECRET` are stable GitHub
  secrets; `generate_env.sh` re-injects them on every infra deploy (never
  rotate casually — `CREDS_*` encrypt stored credentials, `JWT_*` sign
  sessions).
- **Google SSO**: reuses the OpenWebUI prod OAuth client
  (`GOOGLE_CLIENT_ID/SECRET` already server-side). The Google Console MUST
  list the redirect URI
  `https://m3llm.cafe/librechat/oauth/google/callback`
  (built as `${DOMAIN_SERVER}${GOOGLE_CALLBACK_URL}`). Until then the Google
  button fails at `redirect_uri_mismatch` — email/password login is
  unaffected.
- **Account migration**: `.github/workflows/migrate-users.yml`
  (`workflow_dispatch`; unchecked `execute` = dry-run report). Prereq: this
  stack is up. Report prints to the workflow log; passwords/subs never do.
- **Registration toggle**: `LIBRECHAT_ALLOW_REGISTRATION` in the root
  `.env` (default `true` during the pilot, parity with OpenWebUI).

## Deferred to P2.9 (do NOT deploy unvalidated)

The original skeleton's RAG/search services (meilisearch, vectordb,
rag_api) stay out of the pilot — never brought up locally; LibreChat runs
without them (chat search / file parsing degrade). Re-add behind the P2.9
gate with their own validation.
