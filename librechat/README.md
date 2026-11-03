# librechat/ — Phase-2 config skeletons (UNVALIDATED)

Skeletons for the LibreChat side of the OpenWebUI→LibreChat migration
(issue #244). They record the intended Phase-2 shape early so the Phase-1 core
(`m3llm_tools/`, `m3llmctl`, `m3llm-mcp`) has a concrete integration target.

| File | Issue task | What it is |
|---|---|---|
| `librechat.yaml` | P2.4 | Main LibreChat config: LiteLLM custom endpoint (model groups from `litellm/config-litellm.yaml`), the `m3llm-tools-shared` MCP entry (streamable-http → `m3llm-mcp` :8010/mcp), STT placeholder for the P2.6 whisper shim, interface permissions, OIDC/Supabase switch, agents-endpoint tuning. |
| `docker-compose.librechat.yml` | P2.9 | The LibreChat stack (api, mongodb, meilisearch, vectordb, rag_api, `m3llm-tools`, commented whisper-shim) designed to sit beside the root `docker-compose.yml`, which keeps owning caddy/litellm/redis/searxng/stockfish. |
| `Dockerfile.m3llm-tools` | P2.3 | Single deployment unit for the tool layer: python:3.14-slim + `pip install -e ".[tools,opt]"` + both entrypoints (`m3llm-mcp` serves :8010, `m3llmctl` for ops). |

## Status

**UNVALIDATED.** None of these files has been run against a LibreChat
instance, and the image has not been built. Schema keys were checked against
the librechat.ai docs on 2026-11-02; anything that could not be verified is
marked `# UNVERIFIED` inline. Do NOT deploy from this directory as-is.

## What validates them

- **AC-13** — `librechat.yaml` validates (`docker compose config` + server
  startup, which fail-fasts on schema errors) and `m3llm-tools` is reachable
  from the api container.
- **AC-17** — `docker-compose.librechat.yml` comes up locally and serves a
  chat with tools available.
- Both are **Phase 2** gates (P2.3 image build, P2.4 config validation);
  see `doc/migration/porting-matrix.md` and `doc/migration/test-cases.md`.

## Required env (placeholders referenced by these files)

`LITELLM_MASTER_KEY`, `MEILI_MASTER_KEY`, `VECTOR_DB_PASSWORD`,
`LIBRECHAT_CREDS_KEY`/`LIBRECHAT_CREDS_IV` (generate before first up),
`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and the `OPENID_*` set for the
Supabase GoTrue bridge (P3.2). Never commit real values — keep them in the
repo `.env` like every other service.
