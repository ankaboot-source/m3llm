# OpenWebUI Inventory — salvaged P1.12 (Issue #244)

The corrected component inventory of the OWUI deployment (reality: **19 tools /
5 filters / 13 skills**, not the stale 17/3 that AGENTS.md once claimed).
Salvaged here from the P1.12 work because AGENTS.md on `main` is now the Boucle
engine guide and MUST NOT carry project inventory (decision D2 in
[decisions-p1-core.md](decisions-p1-core.md)).

> **Source of truth:** this document is a frozen P1 snapshot. The living,
> machine-readable inventory is **`tools/manifest.json`** (P1.7) — regenerated
> from the code by `python -m m3llm_tools.manifest` and guarded byte-identical
> by the CI `manifest-drift` job (AC-7). Where this page and the manifest
> disagree, the manifest wins. NEVER hand-edit `tools/manifest.json`.

## 1. Tools — 19 (18 portable + `sub_agent` excluded)

Method counts from `tools/manifest.json` (public methods of each `Tools` class —
the units OWUI exposes as individual callable tools; see D15). Total public
methods across the 18 portable tools: **99**.

| # | Tool | Public methods | Rung | Portable? | Notes |
|---|---|---:|---|---|---|
| 1 | `career_tunisia` | 3 | 3 | yes | 7 job boards via curl_cffi; local CV/cover-letter via json2docx; store exemplar (P1.6) |
| 2 | `chitranj` | 12 | 1 | yes | chess/puzzles; Stockfish TCP + Sunfish fallback; HTML pages → ui-html |
| 3 | `diagrams` | 1 | 0 | yes | Mermaid renderer (`generate_schematic`) |
| 4 | `docx2pdf` | 2 | 1 | yes | local Rust converter (pdfitdown); Supabase Storage up/download |
| 5 | `flashcards` | 1 | 0 | yes | `start_flashcards_session` → ui-html |
| 6 | `football_tunisia` | 13 | 2 | yes | kawarji.com + ftf.org.tn via Jina; emitter status events |
| 7 | `gardener` | 4 | 2 | yes | trefle/open-meteo/nominatim; imports `replace_exact_words` from the msa shell |
| 8 | `illustration` | 1 | 2 | yes | 9-provider hotlink aggregation |
| 9 | `json2docx` | 2 | 1 | yes | python-docx generator; optional Supabase Storage upload |
| 10 | `openstreetmap` | 15 | 1 | yes | nominatim + 3 Overpass mirrors + openrouteservice; `show_map` static schema |
| 11 | `openui` | 1 | 0 | yes | `render_openui` → ui-html; `__event_call__` theme fetch |
| 12 | `scisearch` | 7 | 2 | yes | OpenAlex/arXiv/Semantic Scholar/PubMed + Sci-Hub mirror; parity exemplar (TC-MIG-001) |
| 13 | `tunisian_ads` | 8 | 3 | yes | 16 classifieds portals; store follow-up |
| 14 | `tunisian_devoirs` | 7 | 3 | yes | 6 education sites; store follow-up |
| 15 | `tunisian_islamic_tools` | 5 | 1 | yes | aladhan/alquran.cloud/hadith-api/everyayah |
| 16 | `tunisian_news` | 6 | 3 | yes | ~25 RSS/scraped sources; store follow-up |
| 17 | `visuals_core` | 10 | 0 | yes | Plotly-CDN tables/charts/heatmaps/timelines/flowcharts/trees |
| 18 | `weather` | 1 | 1 | yes | open-meteo geocoding + forecast |
| 19 | `sub_agent` | 2 (excluded) | — | **no** | 2,870 lines, 22 distinct `open_webui` imports; NEVER ported — replaced by LibreChat native subagents (see [porting-matrix.md](porting-matrix.md) §1) |

All 19 tools carry a `Valves` class (pydantic `BaseModel`) — all global
deployment config, none per-user (P2.4b verdict, D16).

## 2. Filters — 5 (`plugins/functions/`)

Line counts per [coupling-audit.md](coupling-audit.md) §11. Every filter keeps
its OWUI shell and delegates to a pure `*_kernel.py` (zero `open_webui`
imports, AC-3); LibreChat dispositions in
[porting-matrix.md](porting-matrix.md) §2.

| # | Filter | Lines | Classification | LibreChat disposition |
|---|---|---:|---|---|
| 1 | `error_handler` | 590 | adapter-only | typed exit codes + MCP error mapping |
| 2 | `memory_filter` | 393 | adapter-only (only filter with in-process OWUI ORM use) | LibreChat User Memory via `MemoryStorePort` |
| 3 | `msa_tunisien_filter` | 2654 | adapter-only (~550-entry MSA→Tunisian map) | proxy/middleware shim (P2.7) |
| 4 | `tunisian_holiday_filter` | 226 | adapter-only | always-apply skill |
| 5 | `vision_router` | 64 | adapter-only (smallest, near-pure) | LiteLLM config (evaporates) |

## 3. Skills — 13 (`plugins/skills/*.md`)

OWUI frontmatter (`name`, `description`) + markdown body; converted to
LibreChat `SKILL.md` per the mapping table in
[porting-matrix.md](porting-matrix.md) §3.

| # | File | Name (frontmatter) |
|---|---|---|
| 1 | `plugins/skills/code.md` | `code` |
| 2 | `plugins/skills/conte-tunisien.md` | `conte-tunisien` |
| 3 | `plugins/skills/cuisine.md` | `cuisine` |
| 4 | `plugins/skills/demarches-tunisie.md` | `demarches-tunisie` |
| 5 | `plugins/skills/echecs.md` | `echecs` |
| 6 | `plugins/skills/emploi.md` | `emploi` |
| 7 | `plugins/skills/football.md` | `football` |
| 8 | `plugins/skills/illustration.md` | `illustration` |
| 9 | `plugins/skills/jardinage.md` | `jardinage` |
| 10 | `plugins/skills/pedagogue.md` | `pedagogue` |
| 11 | `plugins/skills/petites-annonces.md` | `petites-annonces` |
| 12 | `plugins/skills/sante.md` | `sante` |
| 13 | `plugins/skills/sciences.md` | `sciences` |

## 4. Adjacent components (counted elsewhere, listed for completeness)

- `scripts/sync_plugins.py` — 2,443 lines, 100% OWUI REST (replaced, P2.8).
- `scripts/build_openwebui.sh` — 7 guarded sed patches (discarded).
- `openweb-ui/` overlay — ~30 files (`src/app.html` + static brand assets; assets portable).
- `knowledge/` — ~19 root files + `administrative/` (8 sub-categories) +
  `edunet_programmes/` (~50+ curricula) + `sources/` (incl. `pdfs/`) → RAG (P3.4).
- `config/SYSTEM_PROMPT.md` — 4 OWUI-native tool refs in 7 lines
  (`search_web`, `add_memory`, `search_memories`, `list_memories`; registry:
  `config/owui_native_refs.json`).
- STT — in-process faster-whisper over `models/whisper-small-ar-ct2/` (shim, P2.6).

---

*Frozen P1 snapshot. For live per-method schemas, output kinds, env vars,
timeouts and rungs, read `tools/manifest.json`.*
