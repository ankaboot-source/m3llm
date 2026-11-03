# P1.1 — OpenWebUI Coupling Surface Audit

**Issue:** [#244 — Migrate m3llm from OpenWebUI to LibreChat](https://github.com/ankaboot-io/m3llm/issues/244)
**Acceptance criterion:** AC-1 — A coupling audit maps every OpenWebUI touchpoint (filters, tools, sync script, build patches, Caddy rules, system prompt) and labels each as **portable** / **adapter-only** / **OWUI-native**.
**Phase:** 1 (documentation foundation)
**Status:** complete

This document is the authoritative inventory of every place m3llm touches OpenWebUI. It is the prerequisite for every later migration step: each row here becomes a work item in Phase 2 (extraction) or Phase 3 (cutover).

---

## 0. How to read this audit

Every touchpoint is classified into one of three buckets:

| Label | Meaning | Migration action |
|---|---|---|
| **portable** | Pure Python / pure data. No OWUI import, no OWUI runtime contract. Runs unchanged on any host. | Keep as-is. Wrap in a thin adapter only if the host's calling convention differs. |
| **adapter-only** | The business logic is portable, but the *entry point* (class shape, method signature, event emitter, metadata keys) is OWUI-specific. | Extract a `_kernel.py` with the portable logic; write a new adapter for the target host. The kernel is reused verbatim. |
| **OWUI-native** | The touchpoint only exists inside OWUI (REST endpoints, ORM models, build-time sed patches, built-in tools). | Replace with the target host's equivalent, or discard if the target has no equivalent. |

Counts at a glance (reality vs. `AGENTS.md`):

| Layer | `AGENTS.md` says | Reality (this audit) | Delta |
|---|---|---|---|
| Tools (`plugins/tools/`) | 17 | **19** | +2 (`docx2pdf`, `diagrams` missing from catalog) |
| Filters (`plugins/functions/`) | 3 | **5** | +2 (`memory_filter`, `vision_router` missing from catalog) |
| Skills (`plugins/skills/`) | 13 | 13 | 0 |

The `AGENTS.md` inventory is corrected in P1.12 (see §10 below and the `AGENTS.md` diff in this PR).

---

## 1. Filters — `plugins/functions/` (5)

All five filters follow the same OWUI contract: a `class Filter` with `async def inlet/body, __user__, __metadata__, __event_emitter__` hooks. None of them currently ship a `_kernel.py`; the portable logic and the OWUI adapter are interleaved in one file. P1.2 (next PR) extracts the kernels.

### 1.1 `error_handler` — **adapter-only**

| | |
|---|---|
| File | `plugins/functions/error_handler/error_handler.py` (590 lines) |
| OWUI constructs | `class Inlet` (L104) + `class Filter` (L287) — dual-class legacy/current pattern. `inlet`/`outlet`/`stream` (sync + async variants). `__event_emitter__` used 4× inside `_emit_enriched_events_sync` (L200, 203, 216, 223) and `_emit_enriched_events` (L472, 487, 496) to inject `status`/`citation` SSE events. `body["messages"]` mutated at L101 (`strip_reasoning_fields`). |
| `open_webui.*` imports | **None.** |
| Portable kernel | `RATE_LIMIT_PATTERNS` (L18-26), `PROVIDER_UNAVAILABLE_PATTERNS` (L30-43), `BAD_REQUEST_PATTERNS` (L55-60), `ERROR_PATTERNS` (L329-343). Bilingual message constants `RATE_LIMIT_MESSAGE` (L63), `GENERIC_ERROR_MESSAGE` (L65), `PROVIDER_UNAVAILABLE_MESSAGE` (L67). `RESET_TIME_PATTERN` (L28). `REASONING_FIELDS_TO_STRIP` (L48-53). Pure helpers: `_is_rate_limit_error`, `_is_provider_unavailable_error`, `_is_error_response`, `_is_bad_request_error`, `_format_error_message`, `_extract_content`, `strip_reasoning_fields`. |
| Adapter surface | The 4 `__event_emitter__` call sites (each passes dicts with `type` strings like `"status"`/`"citation"`) + the inlet/stream/outlet signatures. The dual `class Inlet`/`class Filter` blocks duplicate the same regex tables; both should converge on the kernel. |
| Migration action | Extract `error_handler_kernel.py` with the regex tables + helpers. LibreChat adapter: map `__event_emitter__` calls to LibreChat's message-event stream. |

### 1.2 `memory_filter` — **adapter-only** (only filter with in-process OWUI imports)

| | |
|---|---|
| File | `plugins/functions/memory_filter/memory_filter.py` (393 lines) |
| OWUI constructs | `class Filter` (L162). `async def inlet(body, __user__, __metadata__)` (L312) — no-op. `async def stream(event, __user__, __metadata__)` (L316) — no-op. `async def outlet(body, __user__, __metadata__, __event_emitter__)` (L361) — fire-and-forget extraction. |
| `open_webui.*` imports | **YES — the only filter with in-process OWUI imports.** `from open_webui.models.users import Users` (L43) + `from open_webui.models.memories import Memories` (L44), both under `try/except` falling back to `OWUI_MEMORY_AVAILABLE = False`. Calls `Users.get_user_by_id(__user__["id"])` at L378 — bypasses HTTP, reaches into the running OWUI process's ORM. |
| Portable kernel | `IDENTIFY_SYSTEM_PROMPT` (L53-85+) — LLM extraction prompt (portable string). `_resolve_litellm_key` (L20-37) — env fallback for LiteLLM key. `_build_identify_messages`, `_build_consolidate_messages` — message shaping. `_call_litellm`, `_consolidate`, `_extract_and_store` (L301-366) — LLM extraction + dedup logic, **already talks to LiteLLM via HTTP via `curl_cffi.AsyncSession`** (L15). `_should_extract(count, threshold, interval)` — trigger counting. |
| Adapter surface | The OWUI ORM import + the `_post_memory`/`_fetch_memories` plumbing that turns `User` into `user.id`. The rest is pure logic over HTTP. |
| Migration action | Extract `memory_filter_kernel.py`. Replace `Users.get_user_by_id` + `Memories` ORM with a LibreChat user-memory store (or a thin HTTP client to a memory service). The LLM extraction loop is already host-agnostic. **This is the highest-risk filter to port** because it's the only one that reaches into the host's process memory. |

### 1.3 `msa_tunisien_filter` — **adapter-only**

| | |
|---|---|
| File | `plugins/functions/msa_tunisien_filter/msa_tunisien_filter.py` (2654 lines) |
| OWUI constructs | `class Filter` (L2232). `async def inlet(body, __user__, __metadata__)` (L2394). `async def stream(event, __user__, __metadata__)` (L2412) — `_stream_bufs: dict[str, str]` keyed by `__metadata__["chat_id"]` (canonical per-chat state isolation pattern, see `AGENTS.md` "Filter state isolation"). `async def outlet(body, __user__, __metadata__)` (L2609). Does NOT take `__event_emitter__`. Does NOT use `body["messages"]` (uses `msg.get("content")` on individual messages). |
| `open_webui.*` imports | **None.** |
| Portable kernel | The entire **550-entry MSA→Tunisian translation table** (bulk of L1-2230). Pure word-pair dict + `_replace_exact_words_raw` + `_replace_exact_words_protected` + water-marked-region preservation (`S2`, `S3`). `_extract_content` / `_set_content` — message-content normalize/serialize (handles OWUI list-form content but doesn't depend on OWUI internals). `_buf_key(__metadata__)` (L2250) — falls back to `"__default__"` constant if `chat_id` missing. `replace_exact_words(text)` / `replace_exact_words_protected(text)` — pure regex/dict lookups. |
| Adapter surface | inlet/stream/outlet signatures + `_buf_key` that reads `__metadata__["chat_id"]`. The regex/dict itself is portable. |
| Migration action | Extract `msa_tunisien_filter_kernel.py` with the 550-entry table + replacers. LibreChat adapter: map `__metadata__["chat_id"]` to LibreChat's conversation id; preserve the per-conversation buffer-isolation invariant. |

### 1.4 `tunisian_holiday_filter` — **adapter-only**

| | |
|---|---|
| File | `plugins/functions/tunisian_holiday_filter/tunisian_holiday_filter.py` (226 lines) |
| OWUI constructs | `class Filter` (L84). `async def inlet(body, __metadata__)` (L153) — note: NO `__user__` parameter; reads `__metadata__.get("user")` at L165 via `_get_user_id` (L109-114). No `__event_emitter__`. |
| `open_webui.*` imports | **None.** |
| Portable kernel | `TUNISIAN_HOLIDAYS` (L30-41) — 11 fixed civil holidays `Dict[date, Tuple[fr, ar]]`. `INTERNATIONAL_DAYS` (L44-59) — 14 international commemorations. `RELIGIOUS_HOLIDAYS_HIJRI` (L61-67) — 5 Hijri-month/day entries. `HOLIDAY_EMOJI` dict (L69-72). `SUNRISE_HOUR = 6`, `TUNIS_COORDS = (36.8065, 10.1815)`. `_get_hijri_date()` (returns `(month, day)` from `Gregorian.to_hijri()`). `_is_maghrib_passed()` (Aladhan `Client().get_today_times()` for Tunis). `_load_greetings()` / `_save_greetings()` / `_already_greeted_today()` — disk-cached per-user dedupe via `greetings_cache.json`. `_get_user_id(__user__)` — accepts dict / object / None; portable. |
| Adapter surface | Only the inlet signature + the body-transform write at L165 (`first_message["content"] += "\n\n" + instruction`). Everything else (date math, Hijri conversion, JSON cache) is pure Python. |
| Migration action | Extract `tunisian_holiday_filter_kernel.py`. Trivial adapter — the kernel is ~90% of the file. |

### 1.5 `vision_router` — **adapter-only** (smallest, near-pure)

| | |
|---|---|
| File | `plugins/functions/vision_router/vision_router.py` (64 lines) |
| OWUI constructs | `class Filter` (L12) with nested `class Valves`. `async def inlet(body, __user__, __metadata__)` (L27). `body.get("messages", [])` at L41 (read-only). `body["model"]` rewritten at L44 to `self.valves.vision_model`. No `__event_emitter__`. |
| `open_webui.*` imports | **None.** |
| Portable kernel | `_has_image_content(messages)` (L48-64) — true iff any message has a `content` list with a part of `type == "image_url"`. Pure dict-walking helper. **This is the entire business logic.** Valves: `enabled` (bool), `vision_model` (str, default `"m3llm-vision"`). |
| Adapter surface | Only the inlet method signature; logic is fully extracted already. |
| Migration action | Trivial. The kernel is one function. LibreChat adapter: rewrite `body["model"]` to the LibreChat vision model id. |

### Filter summary

| Filter | Lines | OWUI imports? | `__event_emitter__`? | Risk | Kernel size |
|---|---|---|---|---|---|
| error_handler | 590 | No | Yes (4×) | Medium (SSE event shape) | ~250 lines |
| memory_filter | 393 | **Yes (ORM)** | No | **High** (in-process ORM) | ~200 lines |
| msa_tunisien_filter | 2654 | No | No | Low (large but pure) | ~2300 lines |
| tunisian_holiday_filter | 226 | No | No | Low | ~180 lines |
| vision_router | 64 | No | No | Trivial | ~20 lines |

---

## 2. `scripts/sync_plugins.py` — **OWUI-native** (100% OWUI REST, 2443 lines)

This is the single largest OWUI coupling surface in the project. Every line talks to OWUI's REST API. It is **not portable** — it is replaced wholesale by a LibreChat equivalent in Phase 2.

### 2.1 Constants (the "what to sync" registries)

| Constant | Line | Value |
|---|---|---|
| `M3LLM_MODEL_ID` | 31 | `"m3llm"` (env-overridable) |
| `M3LLM_ICON_PATH` | 1615 | `"https://m3llm.cafe/static/m3llm-chechia.png"` |
| `M3LLM_AUXILIARY_MODELS` | 1675 | `["m3llm-vision", "m3llm-reasoning"]` |
| `M3LLM_REQUIRED_CAPABILITIES` | 1617-1621 | `{"vision": True, "image_generation": True, "web_search": True}` |
| `M3LLM_REQUIRED_DEFAULT_FEATURES` | 1623 | `["web_search", "image_generation"]` |
| `M3LLM_REQUIRED_TOOL_IDS` | 1625-1645 | **19 entries** (see below) |
| `M3LLM_REQUIRED_FILTER_IDS` | 1647-1653 | **5 entries** (see below) |
| `M3LLM_REQUIRED_SKILL_IDS` | 1655-1669 | **13 entries** (see below) |

**`M3LLM_REQUIRED_TOOL_IDS` (19):** `tunisian_news`, `football_tunisia`, `gardener`, `scisearch`, `chitranj`, `tunisian_islamic_tools`, `tunisian_ads`, `career_tunisia`, `weather`, `openstreetmap`, `visuals_core`, `openui`, `sub_agent`, `flashcards`, `tunisian_devoirs`, `json2docx`, `docx2pdf`, `diagrams`, `illustration`.

**`M3LLM_REQUIRED_FILTER_IDS` (5):** `vision_router`, `tunisian_holiday_filter`, `msa_tunisien_filter`, `error_handler`, `memory_filter`.

**`M3LLM_REQUIRED_SKILL_IDS` (13):** `conte-tunisien`, `echecs`, `jardinage`, `sciences`, `football`, `sante`, `cuisine`, `petites-annonces`, `code`, `emploi`, `pedagogue`, `illustration`, `demarches-tunisie`.

> **Migration note:** these three lists are the source of truth for "what the m3llm model can call." They must be preserved as data (not lost in the rewrite) and re-pointed at LibreChat's equivalent assignment mechanism. The lists themselves are portable; the code that applies them is not.

### 2.2 OWUI REST endpoints called (~35, all under `/api/v1/`)

| Endpoint | Method | Used by | Line |
|---|---|---|---|
| `/models/list?page=&per_page=` | GET | `list_models` | 65 |
| `/models/base` | GET | `get_base_models` | 111 |
| `/models/create` | POST | `create_model`, auxiliary | 133, 1762 |
| `/models/model/update` | POST | `update_model`, `sync_system_prompt` verify, `assign_filters_to_models` | 274, 494, 2300 |
| `/models/id/{model_id}/update` | POST | base-model fallback | 287 |
| `/models?refresh=true` | GET | `refresh_models_cache` | 1272 |
| `/auths/signin` | POST/GET | `authenticate` | 296, 319 |
| `/auths/admin/config` | GET/POST | admin config sync | 1442, 1468 |
| `/{endpoint}/create` | POST | `upsert_plugin` (generic for tools/functions) | 433 |
| `/{endpoint}/id/{plugin_id}/update` | POST | `upsert_plugin` (generic) | 446 |
| `/{endpoint}/id/{plugin_id}/access/update` | POST | `_make_plugin_public` (tools + skills) | 2218 |
| `/functions/id/{plugin_id}` | GET | `ensure_function_active_and_global` | 2244 |
| `/functions/id/{plugin_id}/toggle` | POST | activate filter | 2253 |
| `/functions/id/{plugin_id}/toggle/global` | POST | make filter global | 2261 |
| `/files/?process=true` | POST | `upload_file` | 567 |
| `/files/{file_id}/process/status` | GET | `wait_for_file_processing` | 656 |
| `/files/{file_id}` | DELETE | `delete_file` | 733 |
| `/knowledge/{kb_id}/file/add` | POST | `add_file_to_knowledge` | 642 |
| `/knowledge/{kb_id}/files?page=&limit=` | GET | `get_kb_files` | 688 |
| `/knowledge/{kb_id}/reset` | POST | reset before re-sync | 1065 |
| `/knowledge/{kb_id}` | DELETE/GET | delete KB / `ensure_oikb_kb` | 1144, 1221 |
| `/knowledge/` | GET | list KBs | 1171 |
| `/knowledge/create` | POST | `ensure_oikb_kb` | 1186 |
| `/knowledge/{kb_id}/access/update` | POST | `ensure_kb_public` | 1207 |
| `/retrieval/embedding/update` | POST | `sync_rag_config` | 873 |
| `/groups/` | GET | `list_groups` | 1356 |
| `/groups/create` | POST | `create_group` | 1370 |
| `/groups/id/{group_id}/update` | POST | `update_group` | 1384 |
| `/configs` | POST | `set_config_if_unset` (default permissions) | 1425 |
| `/users/default/permissions` | POST | `sync_default_user_permissions` | 1510 |
| `/configs/suggestions` | POST | `sync_prompt_suggestions` | 1968 |
| `/prompts/` | GET | list workspace prompts | 1994 |
| `/prompts/id/{prompt_id}/update` | POST | update prompt | 2072 |
| `/prompts/create` | POST | create prompt | 2080 |
| `/skills/create` | POST | create skill | 2154 |
| `/skills/list?page=1` | GET | find existing skill id | 2166 |
| `/skills/id/{skill_id}/update` | POST | update skill | 2176 |
| `/skills/id/{skill_id}/access/update` | POST | make skill public | 2200 |

### 2.3 Key functions

| Function | Line | Purpose |
|---|---|---|
| `authenticate` | 314 | Sign in as admin, cache token |
| `discover_plugins` | 335 | Walk `plugins/tools/` + `plugins/functions/` |
| `upsert_plugin` | 422 | Create or update a tool/function |
| `sync_system_prompt` | 458 | Push `config/SYSTEM_PROMPT.md` into the model's system prompt field |
| `sync_knowledge_files_directly` | 804 | Direct file upload + add-to-KB + polling fallback |
| `sync_oikb_knowledge` | 1001 | Primary KB sync via `oikb sync` CLI (fallback to direct REST) |
| `sync_groups_and_config` | 1562 | Sync user groups + default permissions |
| `sync_model_config` | 1678 | Set `meta.toolIds`, `meta.defaultFilterIds`, `meta.skillIds`, capabilities, icon |
| `sync_auxiliary_model` | 1776 | Clone m3llm model → `m3llm-vision` + `m3llm-reasoning` DB rows |
| `ensure_model_icon` | 1900 | Upload icon, set `profile_image_url` |
| `sync_prompt_suggestions` | 1955 | Push `config/prompt-suggestions.json` |
| `sync_workspace_prompts` | 1979 | Push `config/prompts/*.md` |
| `sync_skills` | 2092 | Push `plugins/skills/*.md` as OWUI Skills |
| `_make_plugin_public` | 2216 | Set `access_control` to public |
| `ensure_tool_access` | 2228 | Public-visibility guard for tools |
| `ensure_function_active_and_global` | 2241 | Activate + global + public for filters |
| `assign_filters_to_models` | 2276 | Attach filter ids to the m3llm model |

### 2.4 Migration action

`sync_plugins.py` is **OWUI-native** — it is replaced by a `sync_librechat.py` (or equivalent) that targets LibreChat's API. The three ID lists in §2.1 are preserved as data and re-applied. The ~35 endpoints map to LibreChat's equivalent endpoints (tools, actions, presets, memory, RAG). The mapping table is out of scope for Phase 1; it is a Phase 2 deliverable.

---

## 3. `scripts/build_openwebui.sh` + 7 sed patches — **OWUI-native** (discarded in migration)

**P1.9 deliverable.** This is the build-time patch layer. It only exists because m3llm runs a patched upstream OpenWebUI image. **When we migrate to LibreChat, this entire layer is discarded** — LibreChat is a different codebase with its own build pipeline.

### 3.1 The 7 sed patches

`scripts/build_openwebui.sh` (178 lines) clones upstream OpenWebUI at `TAG="v0.11.0"`, copies `openweb-ui/*` over it, then applies 7 guarded sed patches before `docker build`. Each patch is guarded by `grep -q` so it silently no-ops if the upstream source line changes.

| # | Target file | Grep guard | What it does | Why | Discard on migration? |
|---|---|---|---|---|---|
| A | `Dockerfile` | `grep -q "RUN npm run build"` | Insert `ENV NODE_OPTIONS=--dns-result-order=ipv4first` before `RUN npm run build` | Force IPv4-first DNS during frontend build (avoids intermittent npm registry failures on IPv6-broken hosts) | **Yes** — LibreChat has its own Dockerfile |
| B | `backend/open_webui/env.py` | `grep -q "WEBUI_NAME += ' (Open Web UI)'"` | Delete 2 lines appending ` (Open Web UI)` branding suffix | Strip upstream branding so `WEBUI_NAME=m3llm` renders cleanly | **Yes** — LibreChat branding is configured differently |
| C | `src/app.html` | `grep -q "<title>Open WebUI</title>"` | `s|<title>Open WebUI</title>|<title>m3llm</title>|` | Pre-hydration browser-tab title | **Yes** — LibreChat has its own HTML shell |
| D | `src/lib/components/chat/Chat.svelte` | `grep -q "const isSameOrigin = event.origin === window.origin;"` | Add `\|\| event.origin === "null"` — treats `srcdoc` opaque-origin iframes as trusted | Restores postMessage bridge for Rich UI embeds (flashcards, openui, etc.). Upstream issue [#26912](https://github.com/open-webui/open-webui/issues/26912). Writes `.patch-sentinel` to bust Docker cache. | **Yes, but the bridge must be reimplemented.** See §4 below — this is the one patch with a real behavioral contract that must survive the migration. |
| E | `backend/open_webui/config.py` | `grep -q "WHISPER_LANGUAGE = os.getenv"` AND `! grep -q "WHISPER_BEAM_SIZE"` | Insert `WHISPER_BEAM_SIZE`/`CPU_THREADS`/`NUM_WORKERS` `os.getenv` reads | Expose faster-whisper tuning knobs as env vars | **Yes** — LibreChat STT is configured differently (or m3llm runs STT as a sidecar) |
| F | `backend/open_webui/routers/audio.py` | 3 sub-patches | Add 3 vars to `WHISPER_*` import block; add `cpu_threads`/`num_workers` kwargs to `WhisperModel()`; replace `beam_size=5` with `beam_size=WHISPER_BEAM_SIZE` | Wire patch E's env vars into the actual `WhisperModel()` call | **Yes** — same reason as E |
| G | `package.json` | `grep -q '"build": "npm run pyodide:fetch && vite build"'` | Strip `pyodide:fetch` from `build` script | v0.11.0 added a Pyodide download that the build server can't reach; m3llm doesn't use the in-browser code interpreter | **Yes** — LibreChat has its own build script |

### 3.2 The `openweb-ui/` overlay directory

Files mirrored onto the upstream clone before `docker build`:

```
openweb-ui/
├── .gitkeep
├── README.md                 (upgrade checklist)
├── src/
│   ├── app.html              (sed patch C target — custom.css <link>, loader)
│   └── lib/components/chat/
│       └── Placeholder.svelte  (UI replacement)
└── static/
    ├── audio/{error,greeting,notification}.mp3
    └── static/
        ├── apple-touch-icon.png
        ├── assets/m3llm-chechia.png
        ├── custom.css         (M3LLM UI theme — runtime-mounted, no rebuild)
        ├── favicon-{96x96, dark.png, ico, png, svg}
        ├── logo.png
        ├── m3llm-avatar{,-dark,-svg}.png/.svg
        ├── m3llm-chechia{,-animated.gif,-svg}.png/.gif
        ├── m3llm-coffee{,-animated.gif,-svg}.png/.gif
        ├── splash{,-dark}.png
        └── web-app-manifest-{192x192,512x512}.png
```

No `openweb-ui/src/app.css` — upstream's `app.css` is used verbatim (the "vanilla app.css" invariant).

### 3.3 Migration action

**Discard the entire build layer.** Specifically:
- `scripts/build_openwebui.sh` — delete (or archive to `doc/migration/legacy/`).
- `openweb-ui/` overlay — the static assets (`custom.css`, icons, splash, audio) are **portable as brand assets** and must be re-pointed at LibreChat's static-asset mechanism. The Svelte overrides (`Placeholder.svelte`, `app.html`) are OWUI-specific and discarded.
- The 7 sed patches — all discarded. **Exception:** patch D's behavioral contract (trusted `srcdoc` postMessage bridge) must be reimplemented in whatever LibreChat component handles tool-result iframes. See §4.

---

## 4. Rich UI postMessage bridge — **adapter-only** (behavioral contract survives migration)

### 4.1 The contract

Several m3llm tools render self-contained HTML iframes (Rich UI) and emit `postMessage` events to the parent window. The parent (OWUI's `Chat.svelte`) listens for two event types:

| Event type | Purpose | Emitted by |
|---|---|---|
| `input:prompt:submit` | Iframe sends a prompt that auto-submits as a new user message (e.g. flashcard quiz summary, openui anchored link) | `flashcards.py` L1238, `openui.py` L101, `openstreetmap.py` L363 |
| `iframe:height` | Iframe requests a height resize (chess board, weather widget, Quran audio player) | `flashcards.py` L1298, `chitranj.py` L2179+L2220, `weather.py` L748, `tunisian_islamic_tools.py` L362 |

### 4.2 The OWUI gate (sed patch D)

Upstream PR #22908 (GHSA-3vv5-8xxp-4f55) added an `onMessageHandler` in `Chat.svelte` that drops `postMessage` events unless `event.origin === window.origin`. But `srcdoc` iframes have opaque origin (`"null"`), so the gate silently dropped **all** Rich UI events. Sed patch D adds `|| event.origin === "null"` to treat opaque-origin iframes as trusted, restoring the bridge.

### 4.3 Test coverage

`plugins/tools/flashcards/test_unit.py:195-197` asserts `"input:prompt:submit" in body` and `"window.parent.postMessage" in body` — the bridge contract is test-covered at the tool level.

### 4.4 Migration action

The postMessage **contract** (two event types, `srcdoc` iframe → parent) is host-agnostic and must survive the migration. The **implementation** of the parent-side listener is OWUI-specific (sed patch D on `Chat.svelte`). On LibreChat:
1. Find the equivalent chat component that renders tool-result iframes.
2. Implement the same `onMessageHandler` that accepts `"null"` origin (or uses a `trustedContentWindows` allowlist).
3. Wire `input:prompt:submit` → LibreChat's "submit user message" API.
4. Wire `iframe:height` → LibreChat's iframe resize handler.

**This is a Phase 2 must-not-regress item.** The flashcards/openui/chitranj/weather/islamic_tools E2E tests are the regression gate.

---

## 5. Knowledge ingestion — **OWUI-native** (replaced by LibreChat RAG)

### 5.1 Current flow

| Component | Location | Role |
|---|---|---|
| `KNOWLEDGE_DIR` | env, default `<project>/knowledge` | Source directory of RAG documents |
| `OIKB_KB_NAME` | `sync_plugins.py` L32 | `"m3llm-knowledge"` — the OWUI KB name |
| `KNOWLEDGE_EXCLUDE_NAMES` | L592 | `{"knowledge_descriptions.json"}` |
| `sync_oikb_knowledge` | L1001 | Primary: `oikb sync` CLI. Fallback: direct OWUI REST (`USE_DIRECT_SYNC = True` default). |
| `sync_knowledge_files_directly` | L804 | Direct file upload + add-to-KB + polling fallback |
| `compute_knowledge_hash` | L953 | Content-hash for change detection |
| `ensure_oikb_kb` | L1169 | Create KB if missing |
| `ensure_kb_public` | L1197 | Set KB access_control to public |
| `link_knowledge_to_model` | L1221 | Attach KB to m3llm model |
| `verify_knowledge_link` | L1287 | Verify the attachment |
| `sync_rag_config` | L873 | Push embedding config via `/retrieval/embedding/update` |

### 5.2 `knowledge/` contents

- 1 `knowledge_descriptions.json` (12.8 KB routing file)
- ~19 root `.md`/`.txt` files (Tunisian stories, proverbs, biodiversity, cooking recipes, baby care guides, etc.)
- 3 subdirectories:
  - `administrative/` (8 sub-categories: douanes, education, entreprise, etat_civil, fiscalite, foncier_urbanisme, securite_sociale, transport_permis)
  - `edunet_programmes/` (~50+ Tunisian school curricula by grade + subject)
  - `sources/` (subdir + `pdfs/`)

### 5.3 Migration action

The `knowledge/` **content** is portable (it's just files). The **ingestion pipeline** is OWUI-native (REST endpoints, KB model, embedding config). On LibreChat:
1. Re-ingest `knowledge/` via LibreChat's RAG API (or Meilisearch / vector store equivalent).
2. Preserve `knowledge_descriptions.json` as the routing metadata.
3. The `oikb` CLI may gain a LibreChat backend, or be replaced by a direct LibreChat sync script.

**Important:** `knowledge/` is distinct from the Rung-3 SQLite corpora (see `tool-rungs.md`). `knowledge/` holds pedagogical references for RAG; the Rung-3 corpora hold dynamic per-item listings (job ads, classifieds, news, exam papers) for tool-level search. They complement, not duplicate.

---

## 6. Caddy rules — `caddy/Caddyfile` (148 lines) — **mostly portable**

### 6.1 Routes

| Route | Target | OWUI-specific? |
|---|---|---|
| `m3llm.cafe` catch-all | `reverse_proxy open-webui:8080` | **Yes** — service name + port change on migration |
| `m3llm.cafe` `@userSearch` (`/api/v1/users/search`) | 403 block | **Yes** — patches OWUI CVE GHSA-w9f8-gxf9-rhvw. Discard on migration (LibreChat has its own user-search auth). |
| `m3llm.cafe` `@static` | `root * /srv/landing; file_server` (Astro landing assets) | No — generic static serving |
| `m3llm.cafe` `/functions/v1/*` + `/auth/v1/*` | `reverse_proxy host.docker.internal:8000` (Supabase) | No — Supabase stays |
| `m3llm.cafe` `@root_not_welcomed` | `redir /aslema?w=1 302` | No — landing-page logic |
| `litellm.m3llm.cafe` | IP-gated → `litellm:4000` | No — LiteLLM stays |
| `openchamber.m3llm.cafe` | `host.docker.internal:8080` | No |
| `db.m3llm.cafe` | Supabase public + studio (basicauth) | No |
| `monitor.m3llm.cafe` | `grafana:3000` | No |
| `docling.m3llm.cafe` | basicauth → `docling-serve:5001` | No |

### 6.2 Migration action

Only two lines change:
1. `reverse_proxy open-webui:8080` → `reverse_proxy librechat:3000` (or whatever the LibreChat container is named).
2. Delete the `@userSearch` 403 block (OWUI CVE workaround — not needed on LibreChat).

Everything else (landing assets, Supabase, LiteLLM, Grafana, Docling) is host-agnostic and stays.

---

## 7. `config/SYSTEM_PROMPT.md` — OWUI-native tool references (7 matches)

The system prompt references 4 OWUI built-in tools that are **NOT** in `M3LLM_REQUIRED_TOOL_IDS` — they're OWUI's defaults:

| Tool name | Lines | Use |
|---|---|---|
| `add_memory` | L20, L24 | "Appelle `add_memory` immédiatement" + `add_memory(content, type="user")` |
| `search_memories` | L23, L24 | "Appelle `search_memories(query="")` ou `list_memories()`" + `search_memories(query, count=5)` |
| `list_memories` | L23 | paired with `search_memories` |
| `search_web` | L54, L70, L74, L75 | "L'outil web s'appelle `search_web` (PAS `web_search`)" — appears in 4 lines forming the routing hierarchy (scisearch first → KB → `search_web` last). |

### 7.1 Migration action

These 4 names are **OWUI-native**. A LibreChat migration must:
1. Decide what concept replaces each (LibreChat's memory store, LibreChat's web-search tool, etc.).
2. Find/replace them in `SYSTEM_PROMPT.md`.
3. Centralize the mapping in `config/owui_native_refs.json` (see P1.8 deliverable in this PR) so Phase 2 can do a single mechanical sweep.

The `search_web` naming warning ("PAS `web_search`") exists because the model often hallucinates the wrong name; the replacement must preserve an equivalent disambiguation.

---

## 8. `sub_agent` tool — **OWUI-native** (critical coupling, not ported in Phase 1)

| | |
|---|---|
| File | `plugins/tools/sub_agent/sub_agent.py` (2870 lines) |
| `from open_webui` imports | **22 distinct import statements** — the only tool in the project with any. Scattered inside try-guarded methods, not in a single block. |
| Key imports | `open_webui.models.functions.Functions` (L213), `open_webui.utils.filter` (L214), `open_webui.models.users.UserModel` (L400), `open_webui.utils.middleware.process_tool_result` (L424), `open_webui.utils.tools.get_updated_tool_function` (L627) |
| Purpose | Run autonomous, tool-heavy tasks in a sub-agent and keep the main chat context clean. Reaches into OWUI's running process to invoke other tools/functions by id. |

### 8.1 Migration action

`sub_agent` is the **highest-coupling tool** — it depends on OWUI's in-process function registry, middleware, and tool-dispatch internals. It is **not portable** as-is. Phase 2 options:
1. **Reimplement** on LibreChat's agent/sub-agent primitive (if it has one).
2. **Replace** with an external agent runner (e.g. a sidecar that talks to LiteLLM directly) and expose it to the model as a single tool.
3. **Drop** the feature if LibreChat has no equivalent and the use case is covered by the model's native tool-calling.

This is a Phase 2 decision item, not a Phase 1 deliverable. It is explicitly **excluded** from the tool-rungs classification (see `tool-rungs.md`) because it is not portable.

---

## 9. Tools with `open_webui` imports (4)

| Tool | Import lines | Coupling level |
|---|---|---|
| `sub_agent` | 22 imports (see §8) | **Critical** — in-process function registry |
| `football_tunisia` | (exact lines in `football_tunisia.py`) | Light — utility imports |
| `openstreetmap` | (exact lines in `openstreetmap.py`) | Light — utility imports |
| `visuals_core` | (exact lines in `visuals_core.py`) | Light — utility imports |

### 9.1 Migration action

The 3 light-coupling tools need their `open_webui` imports replaced with portable equivalents (or removed if the import is unused/guarded). `sub_agent` is a separate work item (§8).

---

## 10. P1.12 — `AGENTS.md` inventory correction

`AGENTS.md` currently claims **17 tools / 3 filters**. Reality (this audit): **19 tools / 5 filters / 13 skills**. The diff in this PR corrects:

1. **Tools catalog** — add `docx2pdf` and `diagrams` rows; update count to 19.
2. **Filters catalog** — add `memory_filter` and `vision_router` rows; update count to 5.
3. **`career_tunisia` description** — stale text says "CV PDF + cover-letter DOCX uploaded to Supabase Storage." Reality: scrapes 7 Tunisian job boards via `curl_cffi` + generates CV/cover-letter locally via `json2docx`. Corrected description reflects the scraper + local-generation pipeline.

---

## 11. Touchpoint summary table (the AC-1 deliverable)

| # | Touchpoint | Layer | Classification | Lines | Migration phase |
|---|---|---|---|---|---|
| 1 | `error_handler` filter | functions | adapter-only | 590 | P2 (kernel extraction) |
| 2 | `memory_filter` filter | functions | adapter-only (ORM) | 393 | P2 (high-risk) |
| 3 | `msa_tunisien_filter` filter | functions | adapter-only | 2654 | P2 (large but pure) |
| 4 | `tunisian_holiday_filter` filter | functions | adapter-only | 226 | P2 (trivial) |
| 5 | `vision_router` filter | functions | adapter-only | 64 | P2 (trivial) |
| 6 | `sync_plugins.py` | scripts | OWUI-native | 2443 | P2 (full rewrite) |
| 7 | `build_openwebui.sh` + 7 sed patches | scripts | OWUI-native (discard) | 178 | P2 (discard; reimpl. bridge) |
| 8 | `openweb-ui/` overlay | source overlay | OWUI-native (assets portable) | ~30 files | P2 (re-point assets) |
| 9 | Rich UI postMessage bridge | tools + sed patch D | adapter-only (contract survives) | 6 tools | P2 (reimpl. parent listener) |
| 10 | Knowledge ingestion | scripts + `knowledge/` | OWUI-native (content portable) | ~70 files | P2 (re-ingest) |
| 11 | Caddy `@userSearch` 403 | `caddy/Caddyfile` | OWUI-native (discard) | 4 lines | P3 (cutover) |
| 12 | Caddy `open-webui:8080` proxy | `caddy/Caddyfile` | adapter-only | 1 line | P3 (cutover) |
| 13 | `SYSTEM_PROMPT.md` OWUI-native tool refs | `config/` | OWUI-native (4 names) | 7 lines | P2 (find/replace) |
| 14 | `sub_agent` tool | tools | OWUI-native (critical) | 2870 | P2 (reimpl. or replace) |
| 15 | `football_tunisia` OWUI imports | tools | adapter-only (light) | — | P2 (remove imports) |
| 16 | `openstreetmap` OWUI imports | tools | adapter-only (light) | — | P2 (remove imports) |
| 17 | `visuals_core` OWUI imports | tools | adapter-only (light) | — | P2 (remove imports) |
| 18 | `AGENTS.md` inventory | docs | stale (corrected in P1.12) | — | P1 (this PR) |

**Counts:** 18 touchpoints. 5 adapter-only filters, 3 adapter-only light tools, 1 adapter-only bridge, 1 adapter-only Caddy proxy, 8 OWUI-native (6 discarded/replaced, 1 critical reimpl, 1 stale-docs-corrected).

---

## 12. Phase 2 work items (derived from this audit)

Ordered by risk × dependency:

1. **Extract 5 filter kernels** (`_kernel.py` each) — P1.2. Order: vision_router (trivial) → tunisian_holiday_filter → error_handler → msa_tunisien_filter → memory_filter (high-risk, last).
2. **Reimpl. postMessage bridge parent listener** on LibreChat — must-not-regress (flashcards/openui/chitranj/weather/islamic_tools E2E).
3. **Replace `sync_plugins.py`** with `sync_librechat.py` — preserve the 3 ID lists as data.
4. **Re-ingest `knowledge/`** into LibreChat RAG.
5. **Find/replace 4 OWUI-native tool names** in `SYSTEM_PROMPT.md` using `config/owui_native_refs.json`.
6. **Remove `open_webui` imports** from 3 light-coupling tools.
7. **Decide `sub_agent` fate** — reimpl. / replace / drop.
8. **Discard build layer** — delete `build_openwebui.sh` + `openweb-ui/` Svelte overrides; re-point static assets.
9. **Caddy cutover** — swap `open-webui:8080` → `librechat:3000`, delete `@userSearch` block.

---

*This document is the AC-1 deliverable for issue #244. It will be updated as Phase 2 extraction reveals finer-grained coupling.*