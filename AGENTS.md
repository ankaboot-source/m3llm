# AGENTS.md

## Setup
- `cp config/.env.example .env` then set API keys (Litellm, OpenAlex, Trefle, OpenWeatherMap).
- Install deps: `pip install litellm pydantic aladhan hijridate requests feedparser beautifulsoup4 python-dateutil python-chess`

## Plugin Architecture
- Plugins in `plugins/functions/` (filters) and `plugins/tools/` (external tools).
- Each plugin uses a `Valves` class (pydantic.BaseModel) for user-configurable settings.
- Filters implement `outlet(body: dict) -> dict`; tools expose async methods (e.g., `search_papers`).

## Key Tools
- **scisearch**: Academic papers (OpenAlex/arXiv/Sci-Hub). Use for paper search/download queries.
- **gardener**: Tunisia weather (100+ cities) + plant care. Uses Trefle/Open-Meteo APIs.
- **error_handler**: Converts API errors to bilingual (Arabic/French) user messages. Use in all error paths.
- **msa_tunisien_filter**: Translates MSA to Tunisian dialect via exact word matches (no partial regex).
- **tunisian_news**: Aggregates news from Tunisian + international RSS/scraped sources. Dependencies: `feedparser`, `beautifulsoup4`, `python-dateutil`.
- **chitranj** (chess): Interactive chess engine plugin with Stockfish (TCP daemon) / Sunfish fallback and SVG board rendering. Requires `stockfish` service in docker-compose. Dependencies: `python-chess`.

## Testing
- Run all tests: `pytest`
- Run single plugin tests: `pytest plugins/tools/scisearch/test_*.py`
- Tests per plugin: `test_unit.py` (unit) + `test_integration.py` (integration).

## Coding Rules
- Python 3.9+, type hints for public methods.
- Use `requests` (not urllib) for HTTP calls; share sessions via `requests.Session()`.
- All user-facing errors must route through `plugins/functions/error_handler/error_handler.py`.
- No new files unless explicitly requested; modify existing plugin files.

## API Keys (.env)
- `LITELLM_API_KEY`, `OPENALEX_API_KEY`, `TREFLE_API_KEY`, `OPENWEATHER_API_KEY`
- Sci-Hub mirror configurable via `scihub_mirror` valve in scisearch.

## OpenWebUI Customization
- The project uses a **custom fork** of OpenWebUI: `https://github.com/ankaboot-source/open-webui.git#main`.
- A two-tier overlay system allows overriding files at exact paths in the fork:
  1. **Persistent overlay** — `Dockerfile.openwebui` builds from `m3llm/fork-base` (the fork) then `COPY openweb-ui /app/` to add/replace individual files. Survives `docker compose up -d --build`.
  2. **Hot-patch** — `scripts/sync_openwebui.sh` uses `docker cp` for quick iteration without a full rebuild (ephemeral — lost on `docker compose down`).
- Place override files in `openweb-ui/` mirroring the fork's repo structure. E.g., `openweb-ui/backend/main.py` overlays `/app/backend/main.py`, `openweb-ui/static/static/x.png` overlays `/app/static/static/x.png`.
- All other customizations are injected at deploy time via `scripts/sync_plugins.py` (triggered by the `plugin-sync` service in `docker-compose.yml`). Nothing is baked into the OpenWebUI image itself.
- **Do NOT overwrite these when updating OpenWebUI.** The `plugin-sync` service pushes:
  - **`plugins/`** — all function filters and tool plugins (e.g., `msa_tunisien_filter`, `scisearch`, `gardener`, etc.)
  - **`config/`** — `SYSTEM_PROMPT.md` (m3llm's identity/system prompt), `prompt-suggestions.json`, `prompts/` (workspace prompts)
  - **`knowledge/`** — RAG knowledge bases (Tunisian stories, proverbs, Islamic texts, cooking recipes, biodiversity guides, PDFs, etc.)
- Additional customizations synced programmatically: function-to-model assignments, group permissions (`free`/`Prestige`), model icon/capabilities, default model params.
- LiteLLM also has patches for OpenWebUI streaming compatibility: `litellm/fixes/streaming_handler.py` and `litellm/fixes/transformation.py`.

## Git Ignore Rules
- `doc/` folder contains implementation plans — never commit or push it. It's gitignored.

## CI/CD
### deploy.yml — Deploy to Production
- **Trigger**: push to `main`, `repository_dispatch` (ui-updated), or `workflow_dispatch` (manual).
- **Jobs**:
  1. `self-hosted-supabase-functions`: SSH into prod server, clones/pulls the repo, copies Supabase Edge Functions, syncs vault secrets, restarts Supabase containers.
  2. `deploy`: SSH into prod server, clones/pulls the repo, builds patched LiteLLM Docker image, stops host Caddy, generates `.env` from GitHub secrets, runs `docker compose up -d --build`, syncs OpenWebUI plugins, syncs LiteLLM budgets.
- **Secrets**: All sensitive values (API keys, DB passwords) injected via GitHub Secrets, never in the repo.

### db-migrations.yml — Run DB Migrations
- **Trigger**: push to `main` when files under `supabase/migrations/` change, or `workflow_dispatch`.
- **Jobs**:
  1. `supabase-migration`: Links to Supabase cloud project and pushes migrations via Supabase CLI.
  2. `self-hosted-supabase-migration`: SSH into prod server, pulls latest code, runs migrations on the self-hosted Supabase DB.

## Deployment
- Docker: `docker-compose up -d` (Caddy reverse proxy in `caddy/`).
- Manual: `python main.py` (requires .env).

### ⚠️ SSL Certificates Persistence
The `caddy_data` volume contains all TLS certificates issued by Let's Encrypt / ZeroSSL. **Never remove this volume** (`docker volume rm` or `docker compose down -v`). Losing it triggers rate limits (HTTP 429) and causes downtime until the limit resets or an alternate CA (e.g. ZeroSSL) is configured.
