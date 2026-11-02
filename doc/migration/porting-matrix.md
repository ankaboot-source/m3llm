# Porting Matrix — OpenWebUI → LibreChat (P2.1 / AC-12, Issue #244)

Maps **every** component of the OWUI deployment to its LibreChat-side
replacement: 19 tools, 5 filters, 13 skills, knowledge base, STT, LiteLLM,
branding, auth, Valves, and the Rich-UI bridge. This is the AC-12 deliverable.

> **Rules:** every row MUST name exactly one destination and one owning phase.
> A component with no LibreChat equivalent MUST be marked `dropped` with a
> rationale — never left unmapped. Status values: `done` (landed in the P1-core
> increment), `skeleton` (config skeleton committed, UNVALIDATED), `planned`
> (owned by a future phase).

Related documents:
[owui-inventory.md](owui-inventory.md) (source counts) ·
[coupling-audit.md](coupling-audit.md) (AC-1 touchpoints) ·
[tool-rungs.md](tool-rungs.md) (rung classification) ·
[decisions-p1-core.md](decisions-p1-core.md) (D-log) ·
[test-cases.md](test-cases.md) (TC-MIG)

## Overview

```mermaid
flowchart LR
    subgraph OWUI["OpenWebUI (production until P3.6)"]
        T[19 tools\nplugins/tools/]
        F[5 filters\nplugins/functions/]
        S[13 skills\nplugins/skills/]
        K[knowledge/ + oikb sync]
        SP[config/SYSTEM_PROMPT.md]
        STT[In-process faster-whisper STT]
        V[Valves per-tool config]
        RU[Rich UI postMessage bridge\n+ sed patch D]
        BR[Brand: sed patches + custom.css]
        AU[Supabase magic-link / Facebook SSO]
    end
    subgraph CORE["m3llm_tools/ shared core (P1, done)"]
        M[tools/manifest.json]
        CLI[m3llmctl CLI]
        MCP[m3llm-mcp\nstreamable-http :8010/mcp]
        KN[*_kernel.py pure modules]
        ST[SQLite+FTS5 stores]
    end
    subgraph LC["LibreChat (Phase 2/3)"]
        MS[mcpServers entry\nm3llm-tools-shared]
        AG[Agents + Instructions\n+ native subagents]
        SK[SKILL.md skills]
        RAG[RAG API / PGVector]
        WS[whisper shim P2.6]
        ENV[container env vars]
        MUI[mcp-ui UIResource iframes]
        CSS[style.css + tailwind rebuild]
        OIDC[OIDC bridge → Supabase GoTrue]
        PROXY[msa proxy shim P2.7]
    end
    T --> M --> CLI & MCP
    MCP --> MS
    F --> KN
    KN --> PROXY & AG & SK
    S --> SK
    K --> RAG
    SP --> AG
    STT --> WS
    V --> ENV
    RU --> MUI
    BR --> CSS
    AU --> OIDC
```

---

## 1. Tools (19 rows — 18 portable + 1 dropped)

All 18 portable tools are wrapped in place by `m3llm_tools/` generic adapters
(code stays in `plugins/tools/<id>/<id>.py`; the physical move happens at P3.6
cutover). Each tool is exposed **twice** from one core: `m3llmctl` subcommands
and `m3llm-mcp` MCP tools, both driven by `tools/manifest.json`. Rungs and
corpora per [tool-rungs.md](tool-rungs.md).

| # | OWUI tool | Rung | `output_kind` highlights | LibreChat destination | Phase | Status |
|---|---|---|---|---|---|---|
| 1 | `career_tunisia` | 3 | ui-html (CV pages) | adapter + CLI + MCP; **store** (SQLite+FTS5 jobs corpus, exemplar) | P1.4/P1.6 | done (store exemplar) |
| 2 | `chitranj` | 1 (generator) | ui-html (chess game & puzzle HTML) | adapter + CLI + MCP; UIResource iframe (stockfish stays a sidecar container) | P1.4 | done |
| 3 | `diagrams` | 0 (generator) | ui-html (`generate_schematic`, Mermaid CDN) | adapter + CLI + MCP | P1.4 | done |
| 4 | `docx2pdf` | 1 (transform) | text/json | adapter + CLI + MCP (pdfitdown; Supabase Storage up/download stays) | P1.4 | done |
| 5 | `flashcards` | 0 (generator) | ui-html (`start_flashcards_session`) | adapter + CLI + MCP; UIResource iframe (P2.5 verdict ✅) | P1.4 | done |
| 6 | `football_tunisia` | 2 | text/json; emitter status events | adapter + CLI + MCP (status events → `result.meta`; progress notifications P2.10) | P1.4 | done |
| 7 | `gardener` | 2 | text/json | adapter + CLI + MCP (module-level Valves + `load_from_env`; imports `replace_exact_words` from the msa shell — kept compatible) | P1.4 | done |
| 8 | `illustration` | 2 | text/json | adapter + CLI + MCP | P1.4 | done |
| 9 | `json2docx` | 1 (transform) | text/json | adapter + CLI + MCP (local python-docx; optional Supabase Storage upload) | P1.4 | done |
| 10 | `openstreetmap` | 1 (stateless API) | ui-html (`show_map` + HTML map returns) | adapter + CLI + MCP (`__user__`→`{}` shim; `show_map` static schema, List[OsmPOI] param kept off the LLM surface) | P1.4 | done |
| 11 | `openui` | 0 (generator) | ui-html (`render_openui`) | adapter + CLI + MCP (`__event_call__` theme fetch → shim; UIResource iframe P2.5 verdict ✅) | P1.4 | done |
| 12 | `scisearch` | 2 | text/json | adapter + CLI + MCP (parity exemplar, TC-MIG-001/AC-9) | P1.4 | done |
| 13 | `tunisian_ads` | 3 | text/json | adapter + CLI + MCP; store framework ready, per-tool store later | P1.4 (store: follow-up) | done (adapter) |
| 14 | `tunisian_devoirs` | 3 | text/json | adapter + CLI + MCP; store later | P1.4 (store: follow-up) | done (adapter) |
| 15 | `tunisian_islamic_tools` | 1 (stateless API) | ui-html (`get_prayer_times`) + text/json | adapter + CLI + MCP | P1.4 | done |
| 16 | `tunisian_news` | 3 | text/json | adapter + CLI + MCP; store later | P1.4 (store: follow-up) | done (adapter) |
| 17 | `visuals_core` | 0 (generator) | ui-html (`render_*`, Plotly CDN) | adapter + CLI + MCP (UIResource iframe P2.5 verdict ✅) | P1.4 | done |
| 18 | `weather` | 1 (stateless API) | ui-html (`get_weather`) | adapter + CLI + MCP | P1.4 | done |
| 19 | `sub_agent` | — (not classified; excluded from tool-rungs) | — | **dropped — not ported.** 2,870 lines, 22 distinct `open_webui` imports, reaches into OWUI's in-process function registry. LibreChat replacement: **native subagents** (`endpoints.agents` `subagents` capability). | P2 (agents config) | dropped (per issue Out-of-Scope) |

**Cross-cutting tool rules:**
- Valves → container env, naming `M3LLM_<TOOL>_<FIELD>` (see §7).
- Docstrings → manifest `description` (Sphinx + Google styles parsed).
- HTML-returning tools declare `output_kind: ui-html` in the manifest; `m3llm-mcp`
  wraps them as mcp-ui `UIResource` (see §8).
- All 18 tools attach to the main `m3llm-general` agent (issue P2.1 constraint);
  specialised agents carry only what they use.
- The 3 `required_open_webui_version:` frontmatter lines (openstreetmap,
  football_tunisia, visuals_core) are removed to satisfy the AC-2 grep as
  written — see D14 in [decisions-p1-core.md](decisions-p1-core.md).

## 2. Filters (5 rows — kernels extracted; shells stay until cutover)

Each filter keeps its OWUI shell (production runs until P3.6) and delegates to
a pure `plugins/functions/<name>/<name>_kernel.py` with **zero `open_webui`
imports** (AC-3). The LibreChat-side disposition is per issue P2.1.

| # | OWUI filter (lines) | Kernel extracted (P1.2) | LibreChat disposition | Phase | Status |
|---|---|---|---|---|---|
| 1 | `error_handler` (590) | `error_handler_kernel.py` — rate-limit/provider-unavailable/bad-request classification, message shaping, reasoning-field stripping | **Typed errors**: the exit-code taxonomy (0/2/3/4/5/7) in `m3llm_tools/exceptions.py` + MCP error mapping (`McpError` carrying `[exit=N]`). LiteLLM absorbs provider-level retry/rotation. | P1.2 / P1.4 | done |
| 2 | `memory_filter` (393) | `memory_filter_kernel.py` — turn counting, extraction scheduling, prompt builders, `MemoryStorePort` protocol | **LibreChat User Memory** (`memory` agent capability) + agent instructions; the OWUI ORM stays in the shell behind `MemoryStorePort`. Memory export = P3.3. | P1.2 / P3.3 | kernel done |
| 3 | `msa_tunisien_filter` (2654) | `msa_tunisien_filter_kernel.py` — full ~550-entry MSA→Tunisian map verbatim, ﴿﴾ protection, `StreamBuffer` | **Proxy/middleware shim** in front of LibreChat (no supported per-message hook, no prior art upstream — issue R2). Input **and** output paths. Gardener compat: `replace_exact_words` stays importable from the shell. | P2.7 (TC-MIG-008) | kernel done |
| 4 | `tunisian_holiday_filter` (226) | `tunisian_holiday_filter_kernel.py` — holiday tables, hijri dates (optional `hijridate`), greeting cache; maghrib check injected | **Skill with always-apply** semantics (LibreChat skills support every-turn invocation); Aladhan HTTP stays behind the injected `maghrib_checker`. | P2 (skill) | kernel done |
| 5 | `vision_router` (64) | `vision_router_kernel.py` — image-content detection, model rewrite | **Evaporates into LiteLLM config** — vision routing is a gateway concern (`m3llm-vision` group already exists in `litellm/config-litellm.yaml`). | P2.4 (endpoint config) | kernel done |

## 3. Skills (13 rows — `plugins/skills/*.md` → LibreChat SKILL.md)

LibreChat skills are `SKILL.md` files (one directory per skill under
`DEPLOYMENT_SKILLS_DIR`, default `./skill`), imported at startup or via bundle
upload. Frontmatter conversion mapping:

| OWUI frontmatter key | LibreChat SKILL.md frontmatter key | Conversion rule |
|---|---|---|
| `name` | `name` | 1:1 — keep the slug (e.g. `pedagogue`) |
| `description` | `description` | 1:1 — trigger text; MUST stay under ~2,000 chars (library display limit) |
| *(absent)* | `version` | add, starting at `1.0.0` (LibreChat has no built-in versioning; the field is informational) |
| *(absent)* | `author` | add `m3llm` |
| body: "applique la règle de langue du SYSTEM_PROMPT" references | body | rewrite SYSTEM_PROMPT cross-references → agent Instructions references (SYSTEM_PROMPT.md becomes per-agent Instructions, §4) |
| body: OWUI-native tool names (`search_web`, `add_memory`, `search_memories`, `list_memories`) | body | mechanical sweep via `config/owui_native_refs.json` (P1.8) |
| invocation model: OWUI function-call gating | LibreChat: manual / automatic / every-turn | map per skill; `tunisian_holiday` (from filter §2.4) uses the every-turn ("always-apply") mode — exact frontmatter key for every-turn invocation `# UNVERIFIED` (confirm against the Skills docs at P3.5) |

| # | OWUI skill file | LibreChat SKILL.md dir | Notes | Phase | Status |
|---|---|---|---|---|---|
| 1 | `plugins/skills/code.md` | `skill/code/SKILL.md` | — | P3.5 | planned |
| 2 | `plugins/skills/conte-tunisien.md` | `skill/conte-tunisien/SKILL.md` | Tunisian storytelling | P3.5 | planned |
| 3 | `plugins/skills/cuisine.md` | `skill/cuisine/SKILL.md` | recipes; knowledge/ corpus pairing | P3.5 | planned |
| 4 | `plugins/skills/demarches-tunisie.md` | `skill/demarches-tunisie/SKILL.md` | administrative procedures; knowledge/administrative pairing | P3.5 | planned |
| 5 | `plugins/skills/echecs.md` | `skill/echecs/SKILL.md` | chess puzzles; pairs with `chitranj` (Rung-1 companion skill per issue P2.1) | P3.5 | planned |
| 6 | `plugins/skills/emploi.md` | `skill/emploi/SKILL.md` | jobs; **Rung-3 companion skill** for `career_tunisia` (`sync`/`search`/`sql` compound commands — patterns an agent will not infer from schemas) | P3.5 | planned |
| 7 | `plugins/skills/football.md` | `skill/football/SKILL.md` | pairs with `football_tunisia` | P3.5 | planned |
| 8 | `plugins/skills/illustration.md` | `skill/illustration/SKILL.md` | pairs with `illustration` tool | P3.5 | planned |
| 9 | `plugins/skills/jardinage.md` | `skill/jardinage/SKILL.md` | pairs with `gardener` | P3.5 | planned |
| 10 | `plugins/skills/pedagogue.md` | `skill/pedagogue/SKILL.md` | Al-Tadaruj flow — memory-dependent; verify after P3.3 memory migration | P3.5 | planned |
| 11 | `plugins/skills/petites-annonces.md` | `skill/petites-annonces/SKILL.md` | classifieds; **Rung-3 companion skill** for `tunisian_ads` once its store lands | P3.5 | planned |
| 12 | `plugins/skills/sante.md` | `skill/sante/SKILL.md` | — | P3.5 | planned |
| 13 | `plugins/skills/sciences.md` | `skill/sciences/SKILL.md` | pairs with `scisearch` | P3.5 | planned |

## 4. Platform components

| # | OWUI component | LibreChat replacement | Phase | Status |
|---|---|---|---|---|
| 1 | `knowledge/` (~19 root files + `administrative/`, `edunet_programmes/`, `sources/`) + `oikb sync` ingestion (`sync_plugins.py`, OWUI REST) | **RAG API bulk ingestion** (PGVector vectordb + `rag_api` services); content portable, pipeline OWUI-native. Embeddings via LiteLLM (`namoos` group, same as OWUI `RAG_EMBEDDING_MODEL`). | P3.4 | planned |
| 2 | `knowledge/knowledge_descriptions.json` (12.8 KB routing file) | agent instructions / skill text (routing metadata re-expressed for `m3llm-general`) | P3.4 | planned |
| 3 | `config/SYSTEM_PROMPT.md` (OWUI model-config field) | **per-agent Instructions** (`m3llm-general` + specialised agents). The 4 OWUI-native tool refs (`search_web`, `add_memory`, `search_memories`, `list_memories`) swept via `config/owui_native_refs.json`; the `search_web` disambiguation ("PAS `web_search`") MUST be preserved against the LibreChat web-search tool name. | P2.8 (agent creation via admin API) | planned |
| 4 | In-process faster-whisper STT (`models/whisper-small-ar-ct2/`, `WHISPER_*` env in `docker-compose.yml`, 3 sed-patched vars) | **OpenAI-compatible whisper shim** (FastAPI, `/v1/audio/transcriptions`, beam_size/threads/workers shim-side) wired via `speech.stt.openai.url` (+ `speech.stt.allowedAddresses` SSRF exemption for the private host:port) | P2.6 (TC-MIG-009/AC-14) | skeleton (placeholder in `librechat/librechat.yaml`, commented service in `librechat/docker-compose.librechat.yml`) |
| 5 | LiteLLM proxy (`litellm:4000`, patched `streaming_handler.py` inside the OWUI image) | **custom endpoint** in `librechat.yaml` (openAI-compatible, `baseURL: http://litellm:4000/v1`, `apiKey: ${LITELLM_MASTER_KEY}`, model groups from `litellm/config-litellm.yaml`: `m3llm`, `m3llm-reasoning`, `m3llm-vision`, `namoos`, `kharbech`). The patched `streaming_handler.py` becomes dead weight and is discarded with the OWUI image. | P2.4 | skeleton |
| 6 | Brand: WEBUI_NAME/`<title>`/splash sed patches + `openweb-ui/static/static/custom.css` + logo/avatar assets (`openweb-ui/` overlay) | **`client/src/style.css` variables + `client/tailwind.config.cjs`**, rebuild-per-change cadence (no runtime CSS mount — upstream request #5389). Static assets (favicons, avatars, chechia/coffee gifs, notification sounds) are portable files → re-point at the LibreChat client build. | P2 (brand) | planned |
| 7 | Auth: Supabase magic-link + Facebook SSO via `exchange-owui-token` Edge Function (OWUI JWT minting) | **Supabase GoTrue via LibreChat OIDC bridge** (`OPENID_ISSUER`/`OPENID_CLIENT_ID`/`OPENID_CLIENT_SECRET`/`OPENID_SESSION_SECRET`/`OPENID_CALLBACK_URL`/`OPENID_SCOPE` + `ALLOW_SOCIAL_LOGIN`; JWT issuer/audience must match Supabase's config). free/Prestige gating → LibreChat roles/groups. The `exchange-owui-token` bridge is retired at cutover. Per-tool gating → resolve per issue R7 before P2.4. | P3.2 (TC-MIG-011/AC-18) | skeleton (env placeholders) |
| 8 | Valves (per-tool pydantic config, OWUI admin UI) | **container env vars** on the `m3llm-tools` service, naming `M3LLM_<TOOL>_<FIELD>` (tool-internal fallbacks like `SUPABASE_URL` untouched). **P2.4b verdict: ALL Valves in all 18 portable tools are global deployment config** (API keys, toggles, locales, cache TTLs) — the `customUserVars` bucket is **empty**, so one app-level `m3llm-tools-shared` MCP entry suffices and the user-level 15-minute-teardown reconnect cost is avoided (D16). | P1.4 (env wiring done) / P2.4 | done (verdict recorded) |
| 9 | Rich UI postMessage bridge (6 tools + sed patch D, `isSameOrigin` hack) | **mcp-ui `UIResource`** (`mimeType: text/html;profile=mcp-app`) rendered by LibreChat's native `@mcp-ui/client` (v0.8.7+) — `srcDoc` + sandbox, `event.source` check replaces the origin hack, action types `prompt`/`tool`/`intent`, `ui-size-change` for iframe height. Gap: career_tunisia DOCX/PDF download needs `allow-downloads` in `sandboxPermissions`. | P2.5 (emission done in P1 via `m3llm-mcp`; iframe action rewrite P2.5) | partial (UIResource emission done) |
| 10 | `scripts/sync_plugins.py` (2,443 lines, 100% OWUI REST) | new deployment script: `librechat.yaml` generation, manifest validation, skill-dir population, RAG ingestion, agent creation via LibreChat admin API; the 3 `M3LLM_REQUIRED_*` ID lists survive as data | P2.8 | planned |
| 11 | `scripts/build_openwebui.sh` + 7 sed patches + `openweb-ui/` Svelte overlay | **discarded** (documented in coupling-audit §3); assets re-pointed per row 6 | P2/P3.6 | planned (discard) |
| 12 | Caddy: `reverse_proxy open-webui:8080` + `@userSearch` 403 CVE block | swap to the LibreChat api container; delete the `@userSearch` block (OWUI-specific CVE workaround) | P3.6 | planned |
| 13 | OWUI chat history + memories (SQLite `open-webui-data`) | history → custom P3.1 migration script (TC-MIG-010); memories → LibreChat User Memory export (P3.3) | P3.1/P3.3 | planned |

---

*AC-12 deliverable for issue #244. Rows MUST be updated as phases land —
a matrix that drifts from reality is a bug (see AGENTS.md doc self-maintenance).*
