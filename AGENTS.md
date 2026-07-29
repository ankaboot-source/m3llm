# AGENTS.md

## Setup
- `cp config/.env.example .env` then set API keys (Litellm, OpenAlex, Trefle, OpenWeatherMap).
- Install deps: `pip install litellm pydantic aladhan hijridate curl_cffi feedparser beautifulsoup4 python-dateutil python-chess oikb`

## Plugin Architecture
- Plugins live in `plugins/functions/` (filters) and `plugins/tools/` (tools). Each is a self-contained directory that OpenWebUI's sync mechanism (`scripts/sync_plugins.py`) registers into the m3llm workspace model.
- **Tools** expose async methods the LLM can call. A tool plugin must:
  - Provide a `<plugin>.py` module docstring declaring `title`, `author`, `description`, `requirements`, `version`.
  - Define `class Tools:` with a nested `class Valves(BaseModel)` for user-configurable settings (each valve uses `Field(default=..., description=...)`).
  - `__init__` creates `self.valves = self.Valves()` and (for HTTP tools) `self.session = curl_cffi.requests.Session(impersonate="chrome120")` (never `requests.Session()`).
  - Async methods on the class become tool calls (no extra decorator — naming + docstring is enough).
  - An `__init__.py` re-exports `Tools` so the plugin is importable.
- **Functions** (filters) wrap every LLM message. Same `Valves` pattern but live in a `class Pipe:` with an `outlet(body: dict) -> dict` method.
- Plugin dependencies are listed in the docstring `requirements:` line; `scripts/build_openwebui.sh` installs them in the container.
- A4 (210×297 mm) is the standard paper size for every generated document (resume + cover letter). Override per-call only when a user explicitly asks for US Letter.

### Adding a new tool — checklist
1. Create `plugins/tools/<name>/<name>.py` with the `Tools` class + module docstring header.
2. Create `plugins/tools/<name>/__init__.py` re-exporting `Tools`.
3. Add the plugin id to `M3LLM_REQUIRED_TOOL_IDS` in `scripts/sync_plugins.py` so the m3llm workspace model auto-assigns it.
4. Create `plugins/tools/<name>/test_unit.py` and (if needed) `test_integration.py`. Each test class groups related assertions; one fixture provides a fresh `Tools()` instance.
5. If the tool bundles static assets (e.g. a `.docx` template), place them in `plugins/tools/<name>/templates/` or `plugins/tools/<name>/fonts/` — these directories sync to OpenWebUI alongside the `.py`.
6. All user-facing errors must route through `plugins/functions/error_handler/error_handler.py`.

### Assignment vs visibility — what the sync actually does

`M3LLM_REQUIRED_TOOL_IDS` does **not** control whether a tool is public. It only sets `meta.toolIds` on the m3llm workspace model so the **model** can call the listed tools during a chat.

Public visibility is handled **automatically and per-plugin** by `scripts/sync_plugins.py` (`main()` lines 1661-1663):

| Step | What it does | Where |
|---|---|---|
| `upsert_plugin()` | Registers the plugin with OpenWebUI (create or update) | every plugin in `plugins/` |
| `ensure_function_active_and_global()` | For filters: activates + makes global + makes public via `/toggle`, `/toggle/global`, `/access/update` | functions only |
| `ensure_tool_access()` | For tools: checks `access_control`; calls `_make_plugin_public()` if not already public | tools only |

So any plugin dropped under `plugins/tools/<name>/` or `plugins/functions/<name>/` becomes **public by default** on next sync. Adding the id to `M3LLM_REQUIRED_TOOL_IDS` is a **separate** concern — it tells the m3llm workspace model which tools it may call. A tool can be public but not in the model (visible but never invoked), or in the model but not public (model-invoked but invisible to users). The two settings are independent.

## Tools catalog

### `plugins/tools/` — 17 tools

| Plugin | Purpose |
|---|---|
| **career_tunisia** | Tunisia career assistant — CV PDF + cover-letter DOCX uploaded to Supabase Storage. |
| **chitranj** | Play chess against Stockfish (with Sunfish fallback); SVG board rendering. Needs `stockfish` service in docker-compose. |
| **flashcards** | Multiple-choice flashcard sessions — self-contained HTML iframe with brand-consistent 3D-flip UI. |
| **football_tunisia** | Tunisian football data — standings, fixtures, team/player stats, club history. |
| **gardener** | Gardening assistant for Tunisia / Maghreb — Trefle + Open-Meteo APIs. |
| **illustration** | Search free illustrations/stickers/photos (undraw, inkscape, openverse, isorepublic, illlustrations.co, libreclipart). Direct hotlinks, no download, no API key. |
| **json2docx** | Reusable DOCX generator from structured JSON. See schema below. |
| **openstreetmap** | OpenStreetMap utilities (geocoding, reverse geocoding, routing). |
| **openui** | Generative UI components (charts, forms, tables, cards, follow-ups) via OpenUI Lang. |
| **scisearch** | Scientific paper search (OpenAlex, arXiv, Semantic Scholar, PubMed) + PDF download via Sci-Hub mirror (`sci-hub.africa`). |
| **sub_agent** | Run autonomous, tool-heavy tasks in a sub-agent and keep the main chat context clean. |
| **tunisian_ads** | Tunisian classifieds search (Tayara, Affare, Forsa) by category and date. |
| **tunisian_devoirs** | Tunisian homework / exam-paper search (devoirat.net, devoir.tn, tunisiecollege.net, reviserbac.tn). |
| **tunisian_islamic_tools** | Islamic utilities — prayer times, Quran + Hadith citations, Quran audio (Rich UI). |
| **tunisian_news** | News aggregation from Tunisian + international RSS/scraped sources, multi-language categorization. |
| **visuals_core** | High-quality tables, charts, heatmaps, timelines, flowcharts, trees (Markdown/ASCII + HTML + optional Plotly CDN). |
| **weather** | Interactive bilingual weather map with swimming conditions. |

### `plugins/functions/` — 5 filters

| Plugin | Purpose |
|---|---|
| **error_handler** | Converts API errors to bilingual (Arabic/French) user messages. Route every user-facing error through it. |
| **msa_tunisien_filter** | Translates Modern Standard Arabic to Tunisian dialect via exact word matches (no partial regex). |
| **tunisian_holiday_filter** | Holiday greetings on Tunisian civil + Islamic holidays. |

## json2docx — reusable DOCX generator

`plugins/tools/json2docx/` is the canonical tool for any DOCX output the m3llm model produces. Other tools (career_tunisia, future plugins) call into it via direct import rather than going through the LLM loop.

```python
from plugins.tools.json2docx.json2docx import Tools
tools = Tools()
out = tools.generate_docx("resume", content, output_path="/tmp/x.docx")
# Returns the output_path on success, or JSON {"error": "..."} on failure
```

**Template names** (no paths exposed to the agent):

| Aliases | Canonical | Source |
|---|---|---|
| `resume`, `cv` | `resume` | Built programmatically (Title with m3llm Deep Mocha bottom border, Heading 1/2, List Bullet, 2-column skills table) |
| `cover_letter`, `coverletter`, `lm`, `lettre_motivation` | `cover_letter` | Bundled `templates/cover_letter.docx` (A4, white background, m3llm Deep Mocha divider line, Title / Subtitle / Heading 2 styles) |

**Resume JSON shape:**

```json
{
  "name": "Jane Doe",
  "role": "Senior Data Engineer",          // optional subtitle under name
  "language": "ar",                          // optional: ar/he/fa/ur → RTL
  "contact_lines": ["email", "phone"],      // joined with " | "
  "sections": [
    {
      "heading": "Experience",
      "content": [
        {"type": "entry", "title": "Role | Company", "bullets": ["..."]},
        {"type": "paragraph", "text": "..."},
        {"type": "bullets", "items": ["..."]},
        {"type": "skills_columns", "columns": [["a","b"], ["c","d"]]},
        {"type": "table", "rows": [["a","b"],["c","d"]]},
        {"type": "divider"},
        {"type": "page_break"}
      ]
    }
  ]
}
```

**Cover-letter JSON shape:**

```json
{
  "language": "fr",                          // fr or ar (auto-RTL)
  "name": "Jane Doe",
  "contact_lines": ["email", "phone"],
  "date": "27 juin 2026",
  "recipient": ["Company", "HR Manager", "Address"],
  "subject": "Candidature au poste de ...",
  "body_paragraphs": ["Madame, Monsieur,", "..."],
  "closing": "Salutations distinguées,",     // optional
  "signature": "Jane Doe"
}
```

**Markdown in JSON values:** `**bold**` markers are parsed into real bold runs in subject / body / recipient / signature. Plain paragraphs render verbatim.

**Reusability:** any tool can import `Tools` from `plugins.tools.json2docx.json2docx` and call `generate_docx(...)` directly — no need to round-trip through the LLM. See `career_tunisia.career_tunisia._markdown_cover_letter_to_json` for a working example.

## Testing
- Run all tests: `pytest`
- Run single plugin tests: `pytest plugins/tools/scisearch/test_*.py`
- Tests per plugin: `test_unit.py` (unit) + `test_integration.py` (integration).

## Functional E2E Test (browser) — mandatory after any user-facing feature

After deploying a new feature (new tool, new skill, tool behavior change, prompt change, UI customization), the orchestrator MUST run a full end-to-end browser test on **https://m3llm.cafe** before declaring the work done. Unit/integration tests are not enough — they do not validate that the model actually invokes the tool, that the sync assigned it, or that the user sees the expected result.

### Prerequisites — wait for the right deploy flow before testing

A push to `main` can trigger up to **4 independent workflows** depending on which paths changed. Each has a very different duration — testing before the relevant one finishes will hit the old version and give false negatives.

**Step 1 — identify which workflow(s) your change triggered.** Match the files you changed against the `paths:` filters:

| Changed paths | Workflow | What it does | Expected duration |
|---|---|---|---|
| `openweb-ui/static/static/**` only (e.g. `custom.css`) | `deploy.yml` (`STATIC_ONLY=true`) or `deploy-openwebui.yml` (`skip_build=true`) | Restarts the open-webui container to pick up the volume-mounted static file. No image rebuild. | **~3 min** |
| `plugins/**`, `config/**`, `knowledge/**`, `scripts/sync_plugins.py` | `sync_plugins.yml` | Waits for any in-progress deploy, then SSHes in, `docker compose up -d`, runs plugin-sync in background. | **~5 min** (plus any deploy wait) |
| `openweb-ui/src/**`, `openweb-ui/backend/**`, `scripts/build_openwebui.sh` | `deploy-openwebui.yml` | Builds the patched open-webui image (frontend compile) + restarts only open-webui. | **~10-20 min** |
| `litellm/**`, `scripts/sync_budgets.py`, `scripts/deploy_litellm.sh` | `deploy-litellm.yml` | Builds the patched LiteLLM image + restarts only litellm + syncs budgets. | **~10-20 min** |
| `caddy/**`, `docker-compose.yml`, `Dockerfile*`, `landing/**`, `fail2ban/**`, `.env.example`, `scripts/generate_env.sh`, `scripts/convert_whisper_model.sh` | `deploy.yml` (full infra) | Builds OpenWebUI image + landing page (Astro) + Whisper model conversion + full `docker compose down` + `up --build`. | **~20-30 min** |

**Step 2 — wait, then poll every 5 minutes.** Do NOT test until the workflow is `completed` + `success`:

```bash
# List the most recent run of every deploy workflow (pick the one(s) your change triggered):
gh run list --workflow=deploy.yml            --limit 1 --json status,conclusion,headSha,createdAt
gh run list --workflow=deploy-openwebui.yml  --limit 1 --json status,conclusion,headSha,createdAt
gh run list --workflow=deploy-litellm.yml    --limit 1 --json status,conclusion,headSha,createdAt
gh run list --workflow=sync_plugins.yml      --limit 1 --json status,conclusion,headSha,createdAt
```

- Wait the **expected duration** from the table above before the first check.
- If the run is still `in_progress`, wait **5 more minutes** and re-check. Repeat until `completed`.
- If `conclusion` is `failure`, do NOT test — read the workflow logs, fix the deploy, re-push.
- For `sync_plugins.yml`: the sync runs **detached** on the server (`nohup ... &`), so the workflow goes green before the sync finishes. After the green workflow, wait an **extra 2-3 min** for the background sync to complete (check `/var/log/plugin-sync.log` on the server if a tool is "not found").
- For `deploy.yml` full infra: the `plugin-sync` service runs at the end of `docker compose up`, so add **~2 min** after the green workflow before testing plugin/tool behavior.

**Step 3 — confirm the deployed sha matches your commit.** The `headSha` from `gh run list` must match `git rev-parse HEAD` (or the sha you pushed). If it doesn't, a later push raced ahead — re-check the latest run.

**Quick reference — "how long should I wait?"**

| Change type | Wait before first poll | Poll interval |
|---|---|---|
| `custom.css` / static-only | 3 min | 5 min |
| Plugin / config / knowledge / sync script | 5 min | 5 min |
| OpenWebUI source / build script | 15 min | 5 min |
| LiteLLM source / build script | 15 min | 5 min |
| Caddy / compose / landing / Dockerfile / env template | 25 min | 5 min |

### Procedure (run for EACH use case below)

1. **Open a fresh chat** — navigate to `https://m3llm.cafe/` (do NOT use `/new` — it 404s). The home view IS a chat input: it has a `contenteditable` div with id `chat-input` and placeholder "Send a Message" at the bottom of the page. No need to click "New Chat" first — you can type directly into `#chat-input` on the home view. Clicking "New Chat" (button[aria-label="New Chat"]) also works but is unnecessary.
2. **Locate the input** — The chat input is a `contenteditable` div with **`id="chat-input"`** (NOT a textarea). Select with `#chat-input`. Note: `[contenteditable="true"]` and `[contenteditable]` selectors do NOT match it in `browser_query` (likely due to shadow DOM or attribute casing), but `#chat-input` works reliably. Type the query with `browser_type` using selector `#chat-input`.
3. **Submit** — click `button[type="submit"]` (the send button). Do not rely on Enter.
4. **Wait for the tool call** — the assistant message shows `Exploring <tool_name>` while the tool runs. Wait 10-20s (`browser_wait`), then `browser_snapshot`. If still "Exploring", wait again (max 60s).
5. **Read the result** — the snapshot text contains the assistant's final answer + any `View Result from <tool>` blocks. Check:
   - The tool was found (no `Error: Tool "<name>" not found.` — if seen, the sync failed or the plugin id is wrong; check `M3LLM_REQUIRED_TOOL_IDS` in `scripts/sync_plugins.py` and re-trigger sync).
   - The tool returned the expected data shape (images, papers, weather, etc.).
   - The model used the tool output in its answer (not a fallback "I can't search the web" message).
6. **Screenshot for the record** — `browser_screenshot` of the final answer (optional but recommended for regression evidence).

### Iframe limitation — sandboxed tool results cannot be interacted with via browser tools

Tool results that render as Rich UI (HTMLResponse → iframe via `srcdoc`) are sandboxed (`sandbox="allow-scripts allow-popups allow-downloads"`). The browser tools (`browser_click`, `browser_type`, `browser_query`) **cannot traverse into the iframe content** — selectors like `#opt-1` or `#send-btn` inside the iframe will return "Element not found". This is by design (sandbox isolation).

For tools that render iframes (flashcards, openui, visuals_core, etc.):
- **What you CAN verify**: the tool was invoked (snapshot shows "Explored <tool>"), the iframe is rendered (screenshot shows the quiz/chart/UI), the model used the output in its answer.
- **What you CANNOT verify via browser**: clicking buttons inside the iframe, typing into iframe inputs, or the postMessage bridge from iframe to parent.
- **Workaround for code verification**: grep the deployed plugin source (`grep "send-btn\|answers-btn" plugins/tools/flashcards/flashcards.py`) to confirm the new elements are in the code that was synced. Unit tests (`pytest plugins/tools/flashcards/test_unit.py`) cover the HTML structure assertions.

### Mandatory use cases per feature type

| Feature type | Test query (example) | What to verify |
|---|---|---|
| **New tool** | A query that forces the model to call the new tool (e.g. "cherche-moi des illustrations de couscous osbane" for `illustration`) | Tool is invoked, returns data, model uses it |
| **Tool behavior change** | A query that exercises the changed path (e.g. a new provider in `illustration`) | New provider's results appear (check `author`/`source` field for the real hosting site) |
| **New skill** | A query matching the skill's `description` trigger | Model activates the skill persona (tone/style matches the skill markdown) |
| **System prompt change** | A generic greeting or capability question | Model identity/positions match the new prompt |
| **UI customization** (CSS, custom.css) | Any page load | Visual change is applied (theme, fonts, buttons) — screenshot + visual check |
| **Filter change** (error_handler, msa, holiday) | A message that triggers the filter (Arabic MSA input, an API error, a holiday date) | Filter transforms the message as expected |

### Multi-use-case rule
Test **at least 2 distinct use cases** per feature — one happy path (query that should succeed) and one edge case (empty results, bad input, offline upstream). For a new tool, also test a query that should return 0 results from old providers but non-zero from the new one (regression of the original gap).

### Failure handling
- If the tool is "not found": the plugin is not registered or not assigned to the model. Check `scripts/sync_plugins.py` `M3LLM_REQUIRED_TOOL_IDS`, then re-run the sync (`docker compose --profile sync run --rm plugin-sync` on prod, or push a no-op commit to re-trigger deploy).
- If the tool returns an error: check `plugins/functions/error_handler/error_handler.py` routing and the tool's own error path.
- If the model ignores the tool: check the system prompt catalog (`config/SYSTEM_PROMPT.md`) lists the tool, and the tool's docstring is clear enough for the model to pick it.
- Do NOT mark the feature done until at least one happy-path use case passes end-to-end in the browser.

## Coding Rules
- Python 3.9+, type hints for public methods.
- **HTTP client policy — never use `requests`.** Use `curl_cffi` (preferred) or `camoufox` for all outbound HTTP calls. `curl_cffi` impersonates a real browser TLS fingerprint + headers, bypassing Cloudflare / anti-bot blocks that silently break image embedding, scraping, and API calls. Share sessions via `curl_cffi.requests.Session(impersonate="chrome120")`. Prefer `async` HTTP calls (`curl_cffi.AsyncSession` or `camoufox.AsyncCamoufox`) where the calling context is already async; set an explicit `timeout` on every call for a predictable user experience. Never import the `requests` library in new or modified plugin code.
- All user-facing errors must route through `plugins/functions/error_handler/error_handler.py`.
- No new files unless explicitly requested; modify existing plugin files.
- **Filter state isolation — no instance-level mutable state in `stream()`.** OpenWebUI caches `Filter` instances as singletons in `app.state.FUNCTIONS[function_id]` (per-app-process, NOT per-request). Two concurrent chats for the same user share the same Filter instance. Any `self._buf` / `self._cache` / `self._state` mutated in `stream()` will cross-contaminate between concurrent chats. Key any per-stream accumulator by `__metadata__["chat_id"]` (fallback to a constant when metadata is absent). See `plugins/functions/msa_tunisien_filter/msa_tunisien_filter.py` (`_stream_bufs: dict[str, str]` keyed by chat_id) for the canonical pattern. The `outlet()` must `pop(key, None)` only its own chat's buffer, never reset all buffers.

## Debugging m3llm.cafe via the ops account

This section documents how to debug issues on m3llm.cafe using the `ops@ankaboot.io` admin account. It is written to be reusable for any incident, excluding all credentials.

### Authentication via the OpenWebUI REST API

Browser rendering of share URLs is JS-only — `webfetch` returns only the static shell (`![](/static/m3llm-coffee-animated.gif)`). Authenticate via the REST API instead:

1. **Get a token**: `POST https://m3llm.cafe/api/v1/auths/signin` with JSON `{email, password}` → returns `{token}`. Credentials: `ops@ankaboot.io` + the `OPS_PASSWORD` key from `.env` (read via envsitter or python file parse — `.env` cannot be `source`d because line 16 has an unquoted `}` parse error).
2. **Fetch a shared chat**: `GET https://m3llm.cafe/api/v1/chats/share/{share_id}` with header `Authorization: Bearer {token}`. Save raw JSON to `/tmp/chat_{share_id_prefix}.json`.
3. **Other useful endpoints** (all require `Authorization: Bearer {token}`):
   - `GET /api/v1/chats/` — list all chats for the authenticated user (paginated).
   - `GET /api/v1/chats/{chat_id}` — fetch a specific chat by ID (not share ID).
   - `GET /api/v1/models/` — list available models.
   - `GET /api/v1/functions/` — list registered plugins (tools + filters).

### Chat history structure

The share endpoint returns a trimmed view: top-level `chat.messages` is a list of 1 (just the first user message). The **real data** is in `chat.history.messages` — a **dict keyed by full message UUID**. Each message has:
- `role`, `timestamp`, `content` (top-level, empty `""` for assistants)
- `output` (array of Responses-API blocks: `reasoning`, `message`, `function_call`, `function_call_output`)
- `done`, `parentId`, `childrenIds`

The tree root is the message with `parentId=None`; `history.currentId` points to the leaf. Walk the tree via `parentId` (up) and `childrenIds` (down) to reconstruct the conversation flow.

### General debugging steps

1. **Reproduce**: identify the affected chat(s) via share URLs or user reports. Note the `share_id` (the UUID in the URL path after `/s/`).
2. **Fetch**: authenticate + fetch the raw chat JSON via the REST API (see above).
3. **Parse**: walk `chat.history.messages` (dict by UUID), follow `parentId`/`childrenIds` to reconstruct the conversation tree.
4. **Inspect**: for each assistant message, enumerate the `output` array. Each block has a `type` — `reasoning`, `message`, `function_call`, `function_call_output`. The visible text is in `message` blocks' `content` field. Tool calls are in `function_call` blocks (with `name` + `arguments`); tool results are in `function_call_output` blocks.
5. **Isolate**: compare the observed behavior against the expected behavior. Look for anomalies — extra blocks, missing blocks, interleaved content, wrong tool calls, unexpected errors.
6. **Trace**: follow the data flow from the user message → LiteLLM → model → streaming → OpenWebUI filters → frontend. Check each layer for the anomaly.
7. **Rule out layers** (fastest first):
   - **LiteLLM patches**: read `litellm/fixes/streaming_handler.py` and `litellm/fixes/transformation.py`. If `streaming_handler.py` is a verbatim copy of upstream (check `git log` for the adding commit — a full-file insert with no m3llm marker means no-op), and `transformation.py` is image-gen only, the LiteLLM patches are NOT the cause.
   - **OpenWebUI overrides**: check `openweb-ui/` for local patches. The local tree only has frontend CSS/HTML/static assets — no backend Python overrides. Sed patches in `scripts/build_openwebui.sh` are the only source-level backend changes.
   - **Custom filters**: grep `plugins/functions/*/*.py` for `self._` in `stream()` methods. Any instance-level mutable state mutated in `stream()` is a contamination candidate (see Filter state isolation rule above).
   - **Custom tools**: check `plugins/tools/*/*.py` for the tool involved in the anomaly. Look at the tool's error path — all user-facing errors must route through `plugins/functions/error_handler/error_handler.py`.
8. **Confirm**: form a single hypothesis, test minimally, fix the root cause (not the symptom). Add a regression test before the fix.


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

## Speech-to-Text (Whisper / faster-whisper)
- **Engine:** local faster-whisper (CTranslate2 runtime) — `AUDIO_STT_ENGINE=` empty.
- **Model:** `oddadmix/whisper-small-arabic-dialectal` (Whisper-small fine-tune for Arabic dialectal speech), converted to CT2 `int8`.
- **Key env vars:** `WHISPER_MODEL` (container path to CT2 model dir), `WHISPER_LANGUAGE=ar`, `WHISPER_MULTILINGUAL=true`, `WHISPER_COMPUTE_TYPE=int8`, `WHISPER_VAD_FILTER=true`.
- `WHISPER_BEAM_SIZE` (1 = greedy, 5 = default accuracy), `WHISPER_CPU_THREADS` (0 = auto), `WHISPER_NUM_WORKERS` (1 = default).
- **Conversion:** `scripts/convert_whisper_model.sh` — parameterized (`MODEL_ID`, `OUTPUT_NAME`, `QUANTIZATION`), idempotent, runs in a throwaway `python:3.11-slim` container. Called automatically during deploy (after `build_openwebui.sh`, before `docker compose up`).
- **Model storage:** `./models/whisper-small-ar-ct2/` on host (gitignored), mounted read-only at `/app/backend/data/whisper/whisper-small-ar-ct2` in the container.
- **To change the model:** edit the 3 vars at the top of `scripts/convert_whisper_model.sh`, update `WHISPER_MODEL` + volume mount in `docker-compose.yml`, push to `main`.
- **Dead variable:** `AUDIO_STT_MODEL` is read into a `PersistentConfig` but never imported by `audio.py` for the local engine. STT is driven by `WHISPER_MODEL` only. Do not reintroduce it.

## OpenWebUI Customization
- The project customizes **upstream** OpenWebUI (`https://github.com/open-webui/open-webui.git`, pinned via `TAG` in `scripts/build_openwebui.sh`) — there is no git fork. Customization is achieved by overlaying `openweb-ui/*` on top of a shallow clone of upstream, then applying sed patches, before `docker build`. Place files mirroring upstream's repo structure in `openweb-ui/` to patch anything — frontend CSS (`src/app.css` must stay identical to upstream; M3LLM overrides go in `static/static/custom.css`), static assets (`static/static/`), backend code (`backend/`), Svelte component overrides (`src/lib/components/...`), etc.
- Source-level patches are applied at build time via `openweb-ui/` overrides and `scripts/build_openwebui.sh` (clones upstream at the pinned `TAG`, copies `openweb-ui/*` over it, runs sed patches, builds image).
- Runtime customizations are injected after deploy via `scripts/sync_plugins.py` (triggered by the `plugin-sync` service in `docker-compose.yml`).

### Customization layers — system prompt → prompt suggestions → skills → tools / functions

The m3llm model is shaped by **four distinct customization layers**, each with a different scope and lifecycle. They are synced by `scripts/sync_plugins.py` in this order:

| Layer | Location | Scope | What it does | Sync function |
|---|---|---|---|---|
| **1. System prompt** | `config/SYSTEM_PROMPT.md` | Every message | m3llm's identity, personality, positions, values, and a **catalog of available tools** with one `**<name> — <description>**` section per tool (bullet points listing methods + usage rules). This is the model's "consciousness" — it knows who it is and what it can call. | `sync_system_prompt()` |
| **2. Prompt suggestions** | `config/prompt-suggestions.json` | Chat UI only | The clickable suggestion chips shown under the chat input in OpenWebUI. **Pure UI affordance** — they do NOT change model behavior, only surface example prompts to the user. Do not confuse with skills. | synced as a static file |
| **3. Skills** | `plugins/skills/*.md` | Per-conversation, model-invoked | Markdown files with YAML frontmatter (`name`, `description`) that define **specialized personas/workflows** the model activates when the user's intent matches the `description` trigger. Each skill is a detailed instruction set (role, rules, techniques, style, examples) that narrows the model's behavior for a specific domain (pedagogue, jardinage, echecs, cuisine, illustration, etc.). Skills are registered as OpenWebUI Skills and assigned to the model via `M3LLM_REQUIRED_SKILL_IDS`. | `sync_skills()` |
| **4. Tools / Functions** | `plugins/tools/<name>/` and `plugins/functions/<name>/` | Per-message, model-invoked | **Tools** = callable async methods the LLM invokes during a chat (scisearch, gardener, illustration, etc.). **Functions** = filters that wrap every message (error_handler, msa_tunisien_filter, tunisian_holiday_filter). Tools are assigned to the model via `M3LLM_REQUIRED_TOOL_IDS`; filters via `M3LLM_REQUIRED_FILTER_IDS`. | `upsert_plugin()` + `ensure_tool_access()` / `ensure_function_active_and_global()` |

**Key distinctions:**
- **System prompt** = always-on identity + tool catalog (what the model *is* and *can do*).
- **Prompt suggestions** = UI-only chips (what the user *sees* as starting points).
- **Skills** = on-demand personas (how the model *behaves* for a specific task).
- **Tools** = callable functions (what the model *executes* to fetch/generate data).
- **Functions** = message-level filters (how every message is *transformed*).

A skill references tools by name in its markdown (e.g., the `pedagogue` skill tells the model to call `start_flashcard_session`); the tool itself is a separate plugin. Skills are the *strategy*, tools are the *execution*.

### Context economy — one instruction, one place

The model's context is a scarce resource. Every layer (system prompt, skill markdown, tool docstring, KB description) competes for the same attention budget. **Do not duplicate the same instruction across layers** — pick the single best home for it and write it well there. Specifically:

- **Tool docstring is the primary surface for tool selection.** When the model fails to pick the right tool, the first fix is enriching the docstring with the user's actual vocabulary (synonyms, phrasings, anti-patterns), not adding a redundant rule in the system prompt. A well-written docstring is self-sufficient — the model sees it when scanning available methods.
- **System prompt catalog should stay a flat index**, not a second copy of each tool's usage rules. If a tool needs a usage rule, it lives in the docstring; the system prompt only points to the tool by name.
- **Skills describe *how* to behave, not *what tool to call*.** A skill may name a tool, but the tool's calling convention belongs in the docstring, not duplicated in the skill markdown.
- **KB descriptions (`knowledge_descriptions.json`) advertise *what knowledge exists*, not *how to use it*.** Routing rules ("for X, query KB then tool Y") belong in the system prompt's hierarchy section, not in each KB file's description.

When the model misroutes (wrong tool, ignores KB, falls back to `search_web`), the reflex should be: *find the one place where the right signal is missing or poorly worded, and fix it there* — not paste the same instruction into three layers hoping one sticks. Repetition dilutes attention and makes every layer noisier without making any single one more authoritative.

### Sync order in `scripts/sync_plugins.py` `main()`
1. Plugins (tools + functions) → `upsert_plugin()` + access/visibility
2. System prompt → `sync_system_prompt()`
3. Knowledge base → `oikb sync` or fallback API path
4. Workspace prompts (`config/prompts/*.md`) → `sync_prompts()`
5. Skills (`plugins/skills/*.md`) → `sync_skills()`
6. Model config (toolIds, filterIds, skillIds, capabilities) → `sync_model_config()`

### Additional customizations
- **`knowledge/`** — RAG knowledge bases (Tunisian stories, proverbs, Islamic texts, cooking recipes, biodiversity guides, PDFs, etc.)
- Function-to-model assignments, group permissions (`free`/`Prestige`), model icon/capabilities, default model params.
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
**Never** modify `openweb-ui/src/app.html` (or any other HTML file) to inject styles, fonts, or titles. The HTML is reserved for structural upstream patches only.

### ⚠️ CSS Overrides — `custom.css` only, never `app.css`
All M3LLM UI customization (colors, fonts, layout tweaks, hiding buttons, brand overrides) must go in `openweb-ui/static/static/custom.css`. This file is volume-mounted into the container at runtime and served as `/static/custom.css` via a `<link>` in `app.html` — **no rebuild needed** when it changes.

**Never** add M3LLM-specific CSS overrides to `openweb-ui/src/app.css`. That file must stay **identical to upstream** so OpenWebUI upgrades never trigger a rebuild or conflict. `app.css` is baked into the SvelteKit bundle at build time; any m3llm override there leaks into the build and breaks the "vanilla app.css" invariant (see `openweb-ui/README.md` §2). In practice, `openweb-ui/src/app.css` is **deleted** — the build script's `cp -r ./openweb-ui/*` copies nothing for that path, so upstream's app.css is used verbatim. No maintenance, no diff check, no drift risk.

| File | Purpose | Rebuild needed? |
|---|---|---|
| `openweb-ui/static/static/custom.css` | M3LLM overrides (colors, fonts, layout, hidden buttons) | **No** — runtime-mounted |
| `openweb-ui/src/app.css` | **Deleted** — upstream's app.css is used verbatim (no override file exists) | N/A |
| `openweb-ui/src/app.html` | Structural patches only (custom.css `<link>`, loader) | **Yes** |

### Source-level sed patches (build-time)

`scripts/build_openwebui.sh` applies sed patches to upstream `.svelte` source files **after** cloning + copying `openweb-ui/` overrides, **before** `docker build`. These patches are NOT in `openweb-ui/` — they live in the build script itself. Each patch is guarded by `grep -q` so it is silently skipped if the upstream source line changes (e.g. after a version bump). **After every OpenWebUI version bump, verify each sed patch still matches** (see the upgrade checklist in `openweb-ui/README.md`).

#### Active sed patches

There are **8 guarded sed patches** in `scripts/build_openwebui.sh`, each guarded by `grep -q` so it silently no-ops if the upstream source line changes. After every OpenWebUI version bump, verify each `grep -q` pattern still matches the new upstream source (see the upgrade checklist in `openweb-ui/README.md`).

| # | File | Patch | Why | Upstream issue |
|---|---|---|---|---|
| A | `Dockerfile` | Insert `ENV NODE_OPTIONS=--dns-result-order=ipv4first` before `RUN npm run build` | Force IPv4-first DNS resolution during the frontend build (avoids intermittent npm registry failures on IPv6-broken hosts). | None — build-env workaround |
| B | `backend/open_webui/env.py` | Delete the two lines that append `' (Open Web UI)'` to `WEBUI_NAME` | Strip upstream branding suffix from the app name so `WEBUI_NAME=m3llm` renders cleanly. | None — intentional rebrand |
| C | `src/app.html` | `s|<title>Open WebUI</title>|<title>m3llm</title>|` | Pre-hydration browser-tab title (before the Svelte app loads and sets it). | None — intentional rebrand |
| D | `src/lib/components/chat/Chat.svelte` | `const isSameOrigin = event.origin === window.origin;` → add `\|\| event.origin === "null"` | OWUI's own `srcdoc` tool-result iframes have opaque origin (`"null"`), so the `onMessageHandler` gate (added by GHSA-3vv5-8xxp-4f55 / PR #22908) silently drops ALL `input:prompt:submit` postMessages from Rich UI embeds (flashcards, openui, etc.). Treating `"null"` as trusted restores the bridge. | [open-webui/open-webui#26912](https://github.com/open-webui/open-webui/issues/26912) |
| E | `backend/open_webui/config.py` | Insert `WHISPER_BEAM_SIZE`, `WHISPER_CPU_THREADS`, `WHISPER_NUM_WORKERS` env-var reads after `WHISPER_LANGUAGE` | Expose faster-whisper tuning knobs as env vars so STT speed can be tuned without code changes. | None — upstream has no PR for this yet |
| F | `backend/open_webui/routers/audio.py` | (3 sub-patches) Add the 3 new vars to the `WHISPER_*` import block; pass `cpu_threads`/`num_workers` kwargs to `WhisperModel()`; replace hardcoded `beam_size=5` with `beam_size=WHISPER_BEAM_SIZE` | Wire the env vars from patch E into the actual `WhisperModel()` call. faster-whisper on CPU is slow with `beam_size=5` and default thread settings. | None — upstream has no PR for this yet |
| G | `package.json` | `s#"build": "npm run pyodide:fetch && vite build"#"build": "vite build"#` | v0.11.0 added `npm run pyodide:fetch` as a build prerequisite that downloads Pyodide + 18 Python packages from Fastly CDN. The build server can't reach the CDN (ETIMEDOUT). m3llm doesn't use the in-browser code interpreter, so the download is unnecessary. Only patches the `build` script; `dev`/`build:watch` keep pyodide:fetch. | None — build-env workaround |
| H | `backend/open_webui/utils/headers.py` | (2 sub-patches) `quote(user.name.strip(), safe=' ')` → `quote(getattr(user, 'name', '').strip(), safe=' ')`; `user.email.strip(),` → `getattr(user, 'email', '').strip(),` | Upstream v0.11.0 builtin tools (`query_knowledge_files`, `query_knowledge_bases`) construct a minimal `UserModel.model_construct(id=..., role=...)` without setting `name`/`email`, then pass it to the embedding function. With an external embedding engine (`RAG_EMBEDDING_ENGINE=openai/ollama/azure_openai`) AND `ENABLE_FORWARD_USER_INFO_HEADERS=True`, `include_user_info_headers()` accesses `user.name.strip()` / `user.email.strip()` → `AttributeError: 'UserModel' object has no attribute 'name'`. Guarding with `getattr` protects ALL callers (not just the two known builtin tools). | [open-webui/open-webui#26676](https://github.com/open-webui/open-webui/discussions/26676) (discussion, no issue/PR yet) |

**When to remove the patch:** close / remove the sed patch once upstream issue #26912 is resolved (either by accepting the proposed `trustedContentWindows` Set fix or another approach that restores the postMessage bridge for `srcdoc` embeds). After removing it, bump `TAG` in `scripts/build_openwebui.sh` to the fixed release and verify the bridge still works in a browser E2E test.

**Behavioral note:** with this patch, `isSameOrigin` is `true` for opaque origins, so `input:prompt:submit` **auto-submits** (skips the HITL "Confirm Prompt from Embed" dialog). This is acceptable for m3llm because all Rich UI embeds are created by our own tools, not external sources. If upstream ships the `trustedContentWindows` Set approach instead, the HITL dialog will be restored — verify that the dialog works in the E2E test after the upgrade.

**Deploy requirement:** `scripts/build_openwebui.sh` MUST be called by the deploy workflow before `docker compose up`. The `open-webui` service uses a pre-built image (`image: m3llm-prod-open-webui:latest`, no `build:` directive), so `docker compose up -d --build` alone will NOT rebuild the frontend. The deploy workflow calls `bash scripts/build_openwebui.sh` explicitly (see `.github/workflows/deploy.yml`).

## Context Efficiency — Avoid Repeated Token-Heavy Scans

The following patterns were identified by analysing prior OpenCode sessions for this project. They burned the most input tokens and are easy to avoid by reading this section first.

### Most re-read files (read this instead of re-scanning)

| File | Why it gets re-read | Fast path |
|---|---|---|
| `plugins/tools/chitranj/chitranj.py` | Large chess tool (~4 000+ chars); agents re-read to find methods | Use `grep -n "async def\|def " plugins/tools/chitranj/chitranj.py` or `ast_grep_search` with `class Tools:` / `async def $NAME` |
| `plugins/tools/career_tunisia/career_tunisia.py` | CV/PDF generation logic; frequently consulted for signatures | Use grep for `def _markdown_to_docx`, `def generate_cv`, `def generate_cover_letter`; or read `plugins/tools/career_tunisia/README.md` |
| `openweb-ui/static/static/custom.css` | M3LLM UI overrides (colors, fonts, layout, hidden buttons); read repeatedly for color/theme questions | Brand colors and rules are documented above in **Brand Identity**; CSS overrides live in `custom.css`, NOT `app.css` |
| `scripts/sync_plugins.py` | Central sync logic; agents scan for `M3LLM_REQUIRED_TOOL_IDS`, `ensure_tool_access`, etc. | Use grep for `M3LLM_REQUIRED_TOOL_IDS`, `ensure_tool_access`, `assign_filters_to_models` (references in this file) |
| `plugins/tools/flashcards/flashcards.py` | Rich UI iframe generator; large HTML/CSS block | Use grep for `IFRAME_CSP`, `generate_flashcards`, CSS selectors like `#card-stage` |
| `.github/workflows/deploy.yml` | CI/CD steps; re-read to confirm deploy flow | Summary is in **CI/CD** above; grep for `deploy:` or `self-hosted-supabase-functions:` |

### Anti-patterns to avoid

1. **Broad globs (`**/*.py`, `**/*`)** — they return hundreds of files. Prefer a targeted glob (`plugins/tools/<name>/**/*.py`) or a grep with a concrete pattern.
2. **Full-file re-reads of big plugins** — `chitranj.py` and `career_tunisia.py` were read 100+ times across sessions. Use `grep`/`ast_grep` to extract only the method signature or block you need.
3. **Repeated `webfetch` of the same static pages** — e.g. the same Wikipedia chess game was fetched 800+ times. External references that do not change should be inlined as constants or comments in the source file, not fetched per session.
4. **Re-discovering CI/CD details** — the deploy and migration workflows are summarised above; do not re-read the full YAML unless the summary is genuinely insufficient.
5. **Re-scanning for tool/filter IDs in `sync_plugins.py`** — the relevant constants and functions are named in this file; grep by name instead of reading the whole script.

### Cheap alternatives for common lookups

| Need | Cheap way | Expensive way to avoid |
|---|---|---|
| List methods of a plugin | `ast_grep_search` / `grep -n "async def\|def "` | `read` the entire file |
| Find a tool ID registration | `grep "M3LLM_REQUIRED_TOOL_IDS" scripts/sync_plugins.py` | Read all of `sync_plugins.py` |
| Confirm brand colors | Read **Brand Identity** table above | `read openweb-ui/static/static/custom.css` |
| Confirm deploy steps | Read **CI/CD** section above | `read .github/workflows/deploy.yml` |
| Find plugin structure | Read **Plugin Architecture** and checklist above | Glob `plugins/tools/**/*.py` |
| Check running containers | `docker ps --format '{{.Names}}'` | Full `docker compose logs` |

### Agent self-check before a heavy scan

Before running a `read`, `glob`, `webfetch`, or `bash` that is likely to return >5 000 characters, ask:

- Is this information already in `AGENTS.md`?
- Can I get the same answer with `grep`/`ast_grep_search` on a specific file?
- Have I already read this file in the current session? If yes, reuse the content rather than re-read.
- Is the web resource static and already referenced in the codebase? If yes, do not fetch it again.

Following these rules significantly reduces input-token burn on repetitive discovery work.
