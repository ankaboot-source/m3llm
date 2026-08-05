# P1.3 — Tool Rungs Classification

**Issue:** [#244 — Migrate m3llm from OpenWebUI to LibreChat](https://github.com/ankaboot-io/m3llm/issues/244)
**Acceptance criterion:** AC-4 — Each portable tool is classified into a rung (0–5) that dictates its storage strategy on the target host.
**Phase:** 1 (documentation foundation)
**Status:** complete

This document classifies the **18 portable tools** (all tools except `sub_agent`, which is OWUI-native and excluded — see `coupling-audit.md` §8) into storage rungs. The rung dictates whether the tool needs a local persistence layer on LibreChat and, if so, what shape.

---

## 0. The rung ladder

| Rung | Name | Storage | When it applies |
|---|---|---|---|
| **0** | Pure generator | None | Tool renders output from model-provided data. No fetch, no corpus. |
| **1** | Stateless API / transform | None | Tool calls a live API or does a local transform. Each call is independent; no queryable history needed. |
| **2** | Output formatting around Rung 1 | None | Tool aggregates multiple Rung-1 calls and formats the result. No persistent corpus behind it. |
| **3** | Local SQLite + FTS5 mirror | **SQLite + FTS5** | Tool scrapes/aggregates a remote corpus that is large, turns over, and is repeatedly queried. A local mirror enables cross-session search. |
| **4** | Stale / orphan detection | Derived from Rung 3 | Maintenance queries over a Rung-3 store (mark expired items, find dead links). |
| **5** | Trends / similarity / health | Derived from Rung 3 | Analytics over a Rung-3 store (price trends, topic frequency, source health). |

**Rule:** a tool is assigned the **highest** rung whose storage strategy it needs. A tool that both generates a CV (Rung 1 transform) and scrapes job boards (Rung 3 corpus) is Rung 3.

**`knowledge/` is NOT a Rung-3 store.** `knowledge/` is served via `oikb sync` → RAG/PGVector and holds pedagogical references (biodiversity guides, Quran, cooking recipes, curricula). Rung-3 corpora hold **dynamic per-item listings** (job ads, classifieds, news articles, exam papers) for tool-level search. They complement RAG, they don't duplicate it. See `coupling-audit.md` §5.

---

## 1. Summary table (18 portable tools)

| Tool | Rung | Data source | Corpus? | Store verdict |
|---|---|---|---|---|
| **career_tunisia** | **3** | Scrape 7 Tunisian job boards + local CV/cover-letter generator | Yes — job listings | **SQLite + FTS5** |
| **chitranj** | **1** (generator) | Local Stockfish TCP OR in-process Sunfish fallback + static `LESSON_EXERCISES` dict + optional Supabase game persistence | No | **No store** |
| **diagrams** | **0** (generator) | Pure — renders Mermaid from model-provided source via Mermaid CDN | No | **No store** |
| **docx2pdf** | **1** (transform) | Local Rust converter (`pdfitdown`), downloads DOCX from Supabase Storage, uploads PDF back | No | **No store** |
| **flashcards** | **0** (generator) | Pure — renders self-contained HTML iframe from model-provided deck | No | **No store** |
| **football_tunisia** | **2** | Scrapes `kawarji.com` + fallback `ftf.org.tn` via Jina reader; formats as Rich UI events | Marginal — transient per-round tournament data | **No store** (Rung 2) |
| **gardener** | **2** | Live APIs: `trefle.io` (plants), `open-meteo`/`openweathermap` (weather), `nominatim` + `ip-api` (geo) | No (one-shot info calls) | **No store** (Rung 2) |
| **illustration** | **2** | Live aggregation over 9 providers: undraw, inkscape, illlustrations.co, libreclipart, iconify, wikimedia, openverse, isorepublic, searxng | No (keyed hotlink search) | **No store** (Rung 2) |
| **json2docx** | **1** (transform) | Local `python-docx` generator; uploads to Supabase Storage when configured | No | **No store** |
| **openstreetmap** | **1** (stateless API) | `nominatim.openstreetmap.org`, 3× Overpass API mirrors, `openrouteservice` | No | **No store** |
| **openui** | **0** (generator) | Pure — renders OpenUI Lang via OpenUI bundle CDN | No | **No store** |
| **scisearch** | **2** | Live APIs: `api.openalex.org`, `export.arxiv.org`, `api.semanticscholar.org`, NCBI eutils (PubMed) + Sci-Hub mirror for PDF fetch | Marginal — paper search results | **No store** (Rung 2) — see §3 note |
| **tunisian_ads** | **3** | Scrapes 16 Tunisian classifieds portals: tayara, affare, forsa + 13 product catalogs | Yes — listings | **SQLite + FTS5** |
| **tunisian_devoirs** | **3** | Scrapes 6 Tunisian education sites: devoirat, devoir.tn, tunisiecollege, reviserbac, tunitests, bacweb, devoirplus | Yes — exam papers + series | **SQLite + FTS5** |
| **tunisian_islamic_tools** | **1** (stateless API) | Live APIs: `api.aladhan.com/v1` (prayer), `api.alquran.cloud/v1` (Quran), `cdn.jsdelivr.net/gh/fawazahmed0/hadith-api` (Hadith), `everyayah.com` (audio) | No | **No store** |
| **tunisian_news** | **3** | RSS + scraping from ~25 sources: 13 Tunisian + 12 international | Yes — news articles | **SQLite + FTS5** |
| **visuals_core** | **0** (generator) | Pure — renders tables/charts/heatmaps/timelines/flowcharts/trees from model data via Plotly CDN | No | **No store** |
| **weather** | **1** (stateless API) | Live APIs: `geocoding-api.open-meteo.com`, `api.open-meteo.com/v1/forecast` | No | **No store** |

---

## 2. Final count by rung

| Rung | Count | Tools |
|---|---|---|
| **0** (pure generator) | 4 | `diagrams`, `flashcards`, `openui`, `visuals_core` |
| **1** (stateless API / transform) | 7 | `chitranj`, `json2docx`, `docx2pdf`, `openstreetmap`, `tunisian_islamic_tools`, `weather`, `career_tunisia` (transform half) |
| **2** (output formatting around Rung 1) | 4 | `gardener`, `illustration`, `scisearch`, `football_tunisia` |
| **3** (local SQLite + FTS5 mirror) | 4 | `career_tunisia`, `tunisian_ads`, `tunisian_devoirs`, `tunisian_news` |
| **4–5** (derived from Rung 3) | — | Reuse the Rung-3 stores; no separate tools needed |

**Note on `career_tunisia`:** it spans Rung 1 (CV/cover-letter generation via `json2docx`) and Rung 3 (scraper corpus of 7 job boards). It is assigned **Rung 3** as the highest applicable rung — the scraper corpus is the part that benefits from persistence; the CV generator half stays stateless.

---

## 3. Rung-3 corpora — detailed justifications

The 4 Rung-3 tools each scrape a distinct remote corpus that is large, turns over, and is repeatedly queried. Today they use volatile in-process `_scraper_cache` dicts (process-local, not queryable across sessions). A local SQLite + FTS5 mirror enables cross-session search and unlocks Rung-4/5 maintenance + analytics queries.

### 3.1 `career_tunisia` — job listings from 7 boards

- **Corpus:** job listings from `tanitjobs.com`, `keejob.com`, `farojob.net`, `emploi.nat.tn` (ANETI), `tunisietravail.net` (`_scrape_tunisietravail` at `career_tunisia.py:1127`), `emploitunisie.com`, `tunisie-emploi.tn`.
- **Why corpus:** the tool currently uses an in-process `_scraper_cache: dict` (module-level, lines 39-57, 1138) which is volatile, process-local, and not queryable. SQLite + FTS5 lets the agent search across jobs already seen in prior sessions ("which jobs in Sousse match X posted last week") — impossible today without re-scraping.
- **Suggested FTS5 schema:** `(title, company, location, board, posted_date, url, fetched_at)`.
- **Rung 4 candidates:** `stale_jobs` (mark listings >14 days old as expired), `orphans` (listings whose source page no longer exists).
- **Rung 5 candidates:** `salary_trends`, `similar_jobs`, `apply_health` (count apply-CTA hits per board to detect board popularity shift).

### 3.2 `tunisian_ads` — classifieds from 16 portals

- **Corpus:** listings from 16 classifieds portals — the "occasion" group (`tayara`, `affare`, `forsa`) + 13 product catalogs (`mytek`, `spacenet`, `tunisianet`, `sparkauto`, `wamia`, `peaksports`, `pharma-shop`, `drest`, `batam`, `lamode`, `wiki.tn`, `tunisiepara`, `para-pharma`). Defined in the `SITES` dict at `tunisian_ads.py:217-336`.
- **Why corpus:** same as career_tunisia — no on-disk persistence today; only a per-session in-memory cache. Listings turn over weekly, and users frequently re-browse the same category.
- **Suggested FTS5 schema:** `(title, category, region, price, portal, posted_date, url, fetched_at)`.
- **Rung 4 candidates:** `stale_listings` (ads older than 7 days across categories), `orphans` (listings whose source URL now 404s).
- **Rung 5 candidates:** `price_trends` (track a category × region × week timeseries), `similar_listings` (cross-aggregate by title similarity).

### 3.3 `tunisian_devoirs` — exam papers from 6 sites

- **Corpus:** homework/series/cours/bac papers from `devoirat.net`, `devoir.tn`, `tunisiecollege.net`, `reviserbac.tn` (the explicit ones in the docstring) plus `tunitests`, `bacweb` (DataTables `get_subjects.php`), `devoirplus` (PostgREST). Site capabilities matrix (`SITE_CAPABILITIES`) at `tunisian_devoirs.py:494-580`. The tool already pre-computes a `SITE_MAPS_B64` map cache (a *schema* dictionary, not the papers themselves).
- **Why corpus:** papers are stable over multiple years; teachers reuse the same paper across cohorts. SQLite + FTS5 + a `(level, subject, trimester, year, doc_type)` index fits the access pattern perfectly.
- **Important:** this is a *tool-level* corpus distinct from the existing `knowledge/` RAG corpus — `knowledge/` holds pedagogical guides and reference content (e.g. `bidayat al hidaya`), while this corpus holds the actual exam papers themselves.
- **Suggested FTS5 schema:** `(title, level, subject, trimester, year, doc_type, source_site, url, fetched_at)`.
- **Rung 4 candidates:** `stale_papers` (papers from prior bac years auto-archived), `duplicates` (same PDF appearing on multiple sites).
- **Rung 5 candidates:** `paper_difficulty_trends`, `theme_frequency` (which topics appear most across years/levels).

### 3.4 `tunisian_news` — articles from ~25 sources

- **Corpus:** RSS feeds + scraped articles from ~25 sources — 13 Tunisian (`TUNISIA_SOURCES` at `tunisian_news.py:255-348`: `tekiano`, `lapresse`, `letemps`, `gnet`, `radioexpressfm`, `mosaiquefm`, `kapitalis`, `businessnews`, `webdo`, `tunisienumerique`, `rachma`, `kawarji`, etc.) + 12 international (`INTERNATIONAL_SOURCES` lines 350-426: `middleeasteye`, `bbc/world`, `jeuneafrique`, `france24`, `mondoweiss`, `lemonde`, `lorientlejour`, `almasryalyoum`, `bbc/africa`, etc.).
- **Why corpus:** news is the textbook case for Rung 3 — large article volume, fast turnover, repeated "what did X say about Y last week?" queries. Current tool has only a per-process in-memory `_news_cache`. RSS feeds re-emit ~30-100 articles per source per refresh.
- **Suggested FTS5 schema:** `(title, source, category, published_at, url, summary, fetched_at)`.
- **Rung 4 candidates:** `stale_articles` (auto-prune articles older than N days per source), `orphans` (article URLs that now 404).
- **Rung 5 candidates:** `topic_trends` (entity/keyword mentions per week per source), `source_health` (per-source publish rate, last-seen freshness), `similar_articles` (article-level clustering).

---

## 4. Generators — explicit no-store verdicts

| Generator | Storage verdict | Reason |
|---|---|---|
| **chitranj** | **No store.** | `LESSON_EXERCISES` dict (`chitranj.py:1419`, ~25 topics × 3 levels × ~3 exercises) is a *static, versioned, in-code teaching bank* — not a remote corpus. The Stockfish engine is stateless per move. Game records optionally persist to Supabase but that's a per-user artifact, not a queryable corpus. **No Rung 3 — only Rung 1.** |
| **diagrams** | **No store.** | Renders Mermaid source provided by the model; no fetch, no data. |
| **flashcards** | **No store.** | Renders an HTML iframe from a model-provided deck. |
| **json2docx** | **No store.** | Local DOCX generation via `python-docx`; optionally uploads output to Supabase Storage. Pure transform. |
| **openui** | **No store.** | Renders OpenUI Lang markup from model input. |
| **visuals_core** | **No store.** | Renders tables/charts/etc. from model data via Plotly CDN. |

---

## 5. Edge cases — tools on the Rung-2/3 boundary

### 5.1 `scisearch` — Rung 2 today, highest-leverage Rung-3 candidate

`scisearch` searches 4 paper APIs (OpenAlex, arXiv, Semantic Scholar, PubMed) plus a Sci-Hub mirror. It is assigned **Rung 2** by the strict rule (the current tool does not store any results). However, paper metadata is highly stable and OpenAlex is rate-limited — a future `scisearch sync` that mirrors OpenAlex works for "Tunisian research" into a local SQLite would be the **highest-leverage Rung-3 candidate** in the suite if/when the team wants a paper-level analytics dashboard. Flagged for Phase 2 review.

### 5.2 `football_tunisia` — Rung 2, marginal season data

`kawarji.com` data (Ligue 1/Ligue 2 standings, scorer lists, fixtures, H2H) is *real* and *semi-stable across a season* — but turns over so fast (per round) that a SQLite mirror rarely pays for itself unless we want year-over-year season comparisons. Rung 2 stands for the current use cases.

### 5.3 `gardener` and `illustration` — pure aggregators, no corpus

Pure keyword-driven multi-provider aggregators (plants / illustrations). No corpus behind any single provider — caching per-keyword Redis-style would help, but a persistent SQLite mirror is the wrong shape. Rung 2.

---

## 6. Migration action

For each rung, the migration to LibreChat implies:

| Rung | Migration action |
|---|---|
| **0** (4 tools) | Port the renderer verbatim. No storage layer to provision. |
| **1** (7 tools) | Port the API/transform verbatim. No storage layer. Replace any `open_webui` imports (see `coupling-audit.md` §9). |
| **2** (4 tools) | Port the aggregator verbatim. No storage layer. Optional: add a Redis cache for hot keywords (quality-of-life, not required). |
| **3** (4 tools) | **Provision a SQLite + FTS5 sidecar** (or LibreChat's equivalent local-store mechanism). Migrate the scraper to write-through to the mirror. Add Rung-4/5 maintenance jobs. |
| **4–5** | Derived from Rung-3 stores — no separate tool ports needed. |

The 4 Rung-3 tools are the only tools that require new infrastructure on the target host. Everything else ports as-is (modulo the OWUI adapter surface documented in `coupling-audit.md`).

---

*This document is the AC-4 deliverable for issue #244. It will be updated if Phase 2 extraction reveals additional corpus candidates or if `scisearch` is promoted to Rung 3.*