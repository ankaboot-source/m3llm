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
- **chitranj** (chess): Interactive chess engine plugin with Stockfish/Sunfish fallback and SVG board rendering. Dependencies: `python-chess`.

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

## Deployment
- Docker: `docker-compose up -d` (Caddy reverse proxy in `caddy/`).
- Manual: `python main.py` (requires .env).
