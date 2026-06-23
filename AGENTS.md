# AGENTS.md

## Setup
- `cp config/.env.example .env` then set API keys (Litellm, OpenAlex, Trefle, OpenWeatherMap).
- Install deps: `pip install litellm pydantic aladhan hijridate requests feedparser beautifulsoup4 python-dateutil python-chess oikb`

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

## Brand Identity
The m3llm brand uses a warm cream/mocha palette (lightest → darkest):

| Name | Hex | Usage |
|---|---|---|
| Floral White | `#fff8ed` | Light bg / primary button text (light mode) |
| Linen | `#f5efe6` | Light surface |
| Soft Linen | `#ebe4da` | Light surface alt |
| Pale Oak | `#d4c4b4` | Dark-mode primary button bg (cream on dark) |
| Deep Mocha | `#4a3a30` | Light-mode primary button bg / dark accents |
| Dark Coffee | `#3d2b20` | Darkest brand tone |

**Color rules:**
- Light mode: primary buttons = Deep Mocha `#4a3a30` bg + Floral White `#fff8ed` text (on cream surfaces).
- Dark mode: **invert** — primary buttons = Pale Oak `#d4c4b4` bg + Dark Coffee `#3d2b20` text (cream button on dark bg). Never use Deep Mocha/Dark Coffee as a button bg in dark mode (low contrast on `#171717`).
- Secondary/icon buttons stay neutral gray, never mocha.
- The off-brand `#6d3b07` is deprecated — do not reintroduce it.

## API Keys (.env)
- `LITELLM_API_KEY`, `OPENALEX_API_KEY`, `TREFLE_API_KEY`, `OPENWEATHER_API_KEY`
- Sci-Hub mirror configurable via `scihub_mirror` valve in scisearch.

## OpenWebUI Customization
- The project uses a **custom fork** of OpenWebUI: `https://github.com/ankaboot-source/open-webui.git#main`.
- Source-level patches are applied at build time via `openweb-ui/` overrides and `scripts/build_openwebui.sh` (clones fork, copies overrides, builds image). Place files mirroring the fork's repo structure in `openweb-ui/` to patch anything — frontend CSS (`src/app.css`), static assets (`static/static/`), backend code (`backend/`), etc.
- Runtime customizations are injected after deploy via `scripts/sync_plugins.py` (triggered by the `plugin-sync` service in `docker-compose.yml`):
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

## Knowledge Sync (local)

The knowledge base is populated by `scripts/sync_plugins.py`. In production this is triggered by the `plugin-sync` Docker service. For local development you can run it directly:

### Option 1 — Docker (recommended if OWUI stack is running)

```bash
docker compose --profile sync run --rm plugin-sync
```

This mounts `./knowledge`, `./plugins`, and `./config` read-only and runs the full sync including plugins, system prompt, and knowledge base.

### Option 2 — Local Python (with `oikb`)

```bash
export OPENWEBUI_URL=http://localhost:8080
export WEBUI_ADMIN_EMAIL=admin@example.com
export WEBUI_ADMIN_PASSWORD=your-password
# optional: export RAG_OPENAI_API_BASE_URL=... RAG_OPENAI_API_KEY=...
python scripts/sync_plugins.py
```

`oikb` (listed in the deps above) is the primary sync tool — it ingests `knowledge/` files into the OpenWebUI KB via `oikb sync`. If `oikb` is not installed, `sync_plugins.py` falls back to a direct OpenWebUI API path (upload + add-to-KB + poll processing) so local dev still works without it. `KNOWLEDGE_DIR` defaults to the project-local `knowledge/` folder.

### ⚠️ SSL Certificates Persistence
The `caddy_data` volume contains all TLS certificates issued by Let's Encrypt / ZeroSSL. **Never remove this volume** (`docker volume rm` or `docker compose down -v`). Losing it triggers rate limits (HTTP 429) and causes downtime until the limit resets or an alternate CA (e.g. ZeroSSL) is configured.

### ⚠️ No HTML Modifications
**Never** modify `openweb-ui/src/app.html` (or any other HTML file) to inject styles, fonts, or titles. All UI customization must be done via CSS overrides in `openweb-ui/src/app.css` only. The HTML is reserved for structural upstream patches only.
