# LibreChat Migration — Phase 1 Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the agent-native tool core of the OpenWebUI→LibreChat migration (issue #244): shared `m3llm_tools/` package, `m3llmctl` CLI, `m3llm-mcp` server, 5 filter kernels, Rung-3 store framework + career_tunisia exemplar, manifest single-source-of-truth, verification proofs, first CI test gate, and Phase-2 config skeletons.

**Architecture:** Wrap-in-place — the core imports tool logic from `plugins/tools/` (production OWUI keeps running until Phase 3 cutover); thin generic adapters introspect each tool's `Tools` class (methods → JSON Schema) with per-tool override tables. One manifest drives both entrypoints (Typer/click CLI + MCP streamable-http) and the CI drift gate. Filters keep their OWUI shells; pure logic moves to `_kernel.py` modules with zero `open_webui` imports.

**Tech Stack:** Python 3.14 (repo `.python-version`; venv at repo root `.venv/`), pydantic v2, click/typer, `mcp` Python SDK (streamable-http), rich, SQLite+FTS5 (stdlib), pytest + pytest-asyncio (asyncio_mode=auto, unit/integration markers).

**Spec:** `docs/superpowers/specs/2026-11-02-issue-244-librechat-migration-snapshot.md` (verbatim issue #244) + `docs/superpowers/specs/2026-11-02-librechat-p1-core-design.md` (scope & decisions D1–D14). Ground-truth references in worktree: `doc/migration/coupling-audit.md`, `doc/migration/tool-rungs.md`, `config/owui_native_refs.json`.

**Working directory (all paths relative to it):** `/home/buruj/projects/ankaboot-source/m3llm/.worktrees/issue-244-p1-core` (branch `issue-244-p1-core`).

## Global Constraints

- Typed exit codes everywhere: `0` success, `2` usage, `3` not found, `4` auth, `5` upstream API, `7` rate limited.
- Every CLI command carries: `--json`, `--select`, `--compact`, `--csv`, `--quiet`, `--dry-run`, `--stdin`, `--no-input`, `--yes`, `--no-cache`, `--no-color`; auto-JSON when stdout is not a TTY.
- Zero `open_webui` imports inside `m3llm_tools/` and inside every `*_kernel.py`. AC-2 grep: `grep -r "open_webui" plugins/tools/ --include="*.py" | grep -v sub_agent` → zero hits (3 frontmatter lines `required_open_webui_version:` in openstreetmap/football_tunisia/visuals_core get removed — they are optional metadata, no runtime effect).
- `sub_agent` is NEVER ported, wrapped, or imported. Rungs 4–5 insight commands are NOT built. `knowledge/` is NOT mirrored into SQLite.
- Manifest regeneration is byte-identical: deterministic ordering (sorted tool ids, sorted method ids), `json.dumps(..., sort_keys=True, indent=2, ensure_ascii=False)` + trailing newline, NO timestamps/versions-that-change.
- Existing filter/tool tests must keep passing: shells preserve their public API exactly (delegate to kernels; re-export moved names).
- TDD: every task writes failing tests first. Unit tests never touch the network. New-code coverage target >80% (`pytest --cov=m3llm_tools`).
- Commits: conventional (`feat:`/`test:`/`docs:`/`ci:`), made by the orchestrator only — **lanes never run git**.
- Python: use `.venv/bin/python` / `.venv/bin/pytest` (bootstrap installs deps there; if `.venv` is missing, run the bootstrap block from Task 0).

## Review Focus

(uncovered input classes most likely to bite; each is pinned by a test in the owning task)

1. **Arabic/RTL payloads through piped output** — `m3llmctl tunisian_news ... | jq` must emit valid UTF-8 JSON, no mojibake, no ASCII escaping of Arabic (→ Task 4: `test_cli_conventions.py::test_piped_json_preserves_utf8`).
2. **Missing dependency or dead network at invoke time** — actionable `UpstreamError` (exit 5) naming the tool and cause, never a traceback (→ Task 1: `test_registry.py::test_invoke_missing_dep_raises_upstream_error`; Task 4: error-shape tests).
3. **Huge list payloads** — bounded output truncation must keep JSON valid and print the narrowing hint to stderr, not stdout (→ Task 4: `test_cli_conventions.py::test_bounded_output_valid_json_and_hint`).
4. **Bad enum/param values from an LLM** (e.g. openstreetmap categories) — usage error (exit 2) naming the offending flag and the allowed values (→ Task 4: `test_cli_conventions.py::test_bad_enum_usage_error_names_flag`).
5. **Stream-buffer and store-cursor cross-contamination** — msa kernel `StreamBuffer` instances isolated per key; SQLite sync cursors monotonic across runs (→ Task 3: `test_msa_tunisien_filter_kernel.py::test_stream_buffers_isolated`; Task 5: `test_store_career_tunisia.py::test_incremental_cursor`).

---

## Contract — exact interfaces all lanes code against

Module `m3llm_tools/exceptions.py` (Task 1):

```python
class ExitCode(IntEnum):
    OK = 0; USAGE = 2; NOT_FOUND = 3; AUTH = 4; UPSTREAM = 5; RATE_LIMITED = 7

class ToolError(Exception):
    exit_code: ExitCode           # class-level default UPSTREAM
    def __init__(self, message: str, *, hint: str | None = None, offending: str | None = None): ...
    def to_dict(self) -> dict     # {"error": message, "hint": ..., "offending": ..., "exit_code": int}

class UsageError(ToolError):      exit_code = ExitCode.USAGE
class NotFoundError(ToolError):   exit_code = ExitCode.NOT_FOUND
class AuthError(ToolError):       exit_code = ExitCode.AUTH
class UpstreamError(ToolError):   exit_code = ExitCode.UPSTREAM
class RateLimitedError(ToolError):exit_code = ExitCode.RATE_LIMITED
```

Module `m3llm_tools/manifest.py` (Task 1):

```python
OUTPUT_KINDS = ("text", "json", "ui-html")

@dataclass(frozen=True)
class EnvVar:      name: str; required: bool = False; description: str = ""
@dataclass(frozen=True)
class MethodSpec:  id: str; tool: str; method: str; description: str
                   input_schema: dict          # JSON Schema draft-07 subset
                   output_kind: str; timeout_s: int
@dataclass(frozen=True)
class ToolSpec:    id: str; description: str; rung: int; source: str
                   env: tuple[EnvVar, ...]; methods: tuple[MethodSpec, ...]
                   has_store: bool = False

def build_manifest(repo_root: Path | None = None) -> dict
    # {"schema_version": 1, "tools": [asdict(ToolSpec)...]} — deterministic; imports every
    # configured tool module via registry loader; raises ToolError(UPSTREAM) on ImportError
    # unless the tool has a static schema override (see adapters/overrides.py).
    # has_store forward-reference (stores/ package lands in Task 5):
    #   try: from m3llm_tools.stores import STORE_TOOLS
    #   except ImportError: STORE_TOOLS = ()
def emit_manifest(path: Path | None = None, repo_root: Path | None = None) -> Path
    # writes tools/manifest.json (default path REPO_ROOT/"tools/manifest.json")
def check_manifest(repo_root: Path | None = None) -> bool
    # True iff regenerated bytes == file bytes
# python -m m3llm_tools.manifest [--check] [--out PATH]  → exit 0 / (check fail → 1)
```

MethodSpec.id rule: `"<tool>"` when the tool exposes exactly one public method, else `"<tool>.<method>"`. Public method = callable attr of the `Tools` instance, not starting with `_`, not in `EXCLUDED_METHODS` (overrides), including async. Dunder params (`__event_emitter__`, `__event_call__`, `__user__`, `self`) are excluded from schemas and injected by the adapter.

Schema generation: type hints → JSON Schema (`str`→string, `int`→integer, `float`→number, `bool`→boolean, `Optional[X]`→X & not-required, `List[str]`→array/string items, `Enum`/`Literal`→string+enum, unsupported (dataclass/dict-unknown)→object). Descriptions parsed from method docstring: support both `:param name: desc` (Sphinx) and `Args:\n  name: desc` / `name (type): desc` (Google) styles; first docstring paragraph → MethodSpec.description. Params without default → `required`.

Module `m3llm_tools/registry.py` (Task 1):

```python
@dataclass
class ToolResult:
    content: str | dict | list    # ui-html → str of HTML; json → dict/list; text → str
    kind: str                     # "text" | "json" | "ui-html"
    meta: dict = field(default_factory=dict)   # {"status_events": [...], "tool": ..., "method": ...}

class EventEmitterShim:           # async __call__(dict) — collects events into .events list
    events: list[dict]
async def event_call_shim(payload: dict) -> dict   # returns {"action": True} (auto-confirm)

def repo_root() -> Path           # Path(__file__).resolve().parents[1]; ensures sys.path
def load_tool_module(tool_id: str) -> ModuleType    # import plugins.tools.<id>.<id>
def get_adapter(tool_id: str) -> "GenericToolAdapter"   # cached; NotFoundError if unknown
def list_tool_ids() -> list[str]  # sorted ids from adapters/overrides.py TOOL_META

class GenericToolAdapter:
    tool_id: str
    spec: ToolSpec
    def instance(self)            # Tools() with Valves env-applied (cached)
    async def invoke(self, method: str, arguments: dict, *, assume_yes: bool = False,
                     emitter: EventEmitterShim | None = None) -> ToolResult
    def describe(self, method: str | None = None) -> dict
```

`invoke` wraps the call: sync methods run directly, async awaited; `HTMLResponse`/`Response` → `ToolResult(html_str, "ui-html")` (decode `.body`); `dict`/`list` → json; `str` starting (after strip) with `<html`/`<!doctype` → ui-html, else text. Exceptions: `ToolError` re-raised; `ImportError`→`UpstreamError("missing dependency ...")`; `requests/curl_cffi/httpx` network errors→`UpstreamError`; HTTP 401/403 detected in message→`AuthError`; 429→`RateLimitedError`; unknown `Exception`→`UpstreamError` with class name. Dunders injected: `__event_emitter__`→emitter shim (only if param exists), `__event_call__`→event_call_shim honoring assume_yes, `__user__`→`{}`.

Module `m3llm_tools/settings.py` (Task 1):

```python
def valve_env_name(tool_id: str, field: str) -> str    # "M3LLM_" + tool.upper() + "_" + field.upper()
def apply_valves(tool_id: str, valves_obj) -> None
    # for each pydantic field: if env valve_env_name set → coerce (bool/int/float/str/json for lists) & set.
    # Tool's own internal env fallbacks (SUPABASE_URL etc.) remain untouched.
```

Module `m3llm_tools/output.py` (Task 1):

```python
MAX_ITEMS = 50; COMPACT_STR_LIMIT = 200
def render(result: ToolResult, *, json_mode: bool | None = None, compact: bool = False,
           select: list[str] | None = None, csv_mode: bool = False, quiet: bool = False,
           color: bool = True, is_tty: bool = False) -> str      # stdout payload
def render_stderr(result: ToolResult, *, truncated: int = 0, quiet: bool = False) -> str
```

Auto-JSON when `json_mode is None and not is_tty`. TTY + json kind → rich table. `--select` keeps only listed top-level keys (list-of-dicts: per item). `--compact`: drop null/empty values, drop keys `{"raw","debug","meta","html","content_raw"}`, truncate strings > COMPACT_STR_LIMIT with "…". High-gravity guarantee (TC-MIG-003): compact never drops non-empty scalar depth-1 keys except the excluded set. `--csv`: list-of-dicts → csv (union of keys, sorted). Bounded: list > MAX_ITEMS → first MAX_ITEMS, `truncated` count returned via stderr hint `"showing first 50 of N — narrow with filters or --select"`.

Module `m3llm_tools/adapters/overrides.py` (Tasks 1–2):

```python
@dataclass(frozen=True)
class ToolMeta:
    rung: int; output_kind_defaults: dict[str, str] = {}   # method → kind override
    timeouts: dict[str, int] = {}; exclude_methods: tuple[str, ...] = ()
    static_schemas: dict[str, dict] = {}                   # method → full MethodSpec-dict (no import needed)
    descriptions: dict[str, str] = {}                      # method → description override (Contract ext, Task 1 report: 22 methods lack docstrings)
    notes: str = ""
TOOL_META: dict[str, ToolMeta]   # all 18 tools; rungs per doc/migration/tool-rungs.md:
# rung 0: diagrams, flashcards, openui, visuals_core
# rung 1: chitranj, json2docx, docx2pdf, openstreetmap, tunisian_islamic_tools, weather, career_tunisia
# rung 2: gardener, illustration, scisearch, football_tunisia
# rung 3: career_tunisia(store), tunisian_ads, tunisian_devoirs, tunisian_news   ← career_tunisia rung=3, others rung as listed
# (career_tunisia appears once with rung=3, has_store=True; its transform half is rung-1 per audit)
# ui-html output kinds: flashcards.start_flashcards_session, openui.render_openui, diagrams.generate_schematic,
#   visuals_core.render_* (embed-capable → ui-html), chitranj.start_chess_game & puzzle HTML methods,
#   weather.get_weather, tunisian_islamic_tools.get_prayer_times, openstreetmap.show_map (+HTML map returns)
# exclude_methods: openstreetmap.show_map takes List[OsmPOI] → exclude from LLM surface? NO — keep with static_schema
```

NOTE the rung conflict is resolved thus: `career_tunisia` rung=3 (highest applicable per tool-rungs rule); tool-rungs "career_tunisia (transform half)" rung-1 note goes into `ToolMeta.notes`.

Module `m3llm_tools/store.py` (Task 5):

```python
@dataclass
class SyncReport: fetched: int = 0; inserted: int = 0; updated: int = 0; skipped: int = 0; cursor: str = ""
class SyncProvider(Protocol):
    async def fetch(self, cursor: str | None) -> AsyncIterator[dict]: ...
class FixtureProvider:            # loads list[dict] from a JSON file; cursor = str(index)
    def __init__(self, path: Path): ...
class ToolStore:
    tool_id: str; SCHEMA_VERSION: int = 1
    def __init__(self, db_path: Path | None = None): ...   # default store_dir()/<tool_id>.db
    def connect(self) -> sqlite3.Connection                 # row_factory, WAL
    def initialize(self) -> None                            # CREATE TABLEs + FTS5 + sync_meta; PRAGMA user_version
    def sync(self, provider: SyncProvider, *, dry_run: bool = False) -> SyncReport
    def search(self, query: str, *, limit: int = 20, offset: int = 0,
               filters: dict | None = None) -> list[dict]   # FTS5 MATCH + filters on columns
    def sql(self, statement: str) -> list[dict]             # SELECT-only; else UsageError
    def upsert(self, table: str, rows: list[dict], key: str) -> tuple[int, int]  # (inserted, updated)
def store_dir() -> Path            # Path(os.environ.get("M3LLM_STORE_DIR", "~/.local/share/m3llm")).expanduser()
def get_store(tool_id: str) -> ToolStore | None   # from m3llm_tools.stores registry; None if no store
```

Module `m3llm_tools/stores/career_tunisia.py` (Task 5) — columns exactly per `doc/migration/tool-rungs.md` §3.1: table `jobs(id INTEGER PK, title, company, location, board, posted_date, url UNIQUE, fetched_at)`; FTS5 `jobs_fts(title, company, location, board, content=jobs)`; `sync_meta(board TEXT PK, cursor TEXT, last_sync TEXT)`. `CareerTunisiaStore(ToolStore)`; `LiveProvider` wraps the plugin's per-board scrapers via `load_tool_module("career_tunisia")` (network); `FixtureProvider` for tests.

Module `m3llm_tools/cli.py` (Task 4):

```python
def build_app(manifest: dict | None = None) -> click.Group
def main() -> int      # entry: console_script m3llmctl = m3llm_tools.cli:main
```

Structure: root click Group `m3llmctl` → one sub-Group per tool id → one Command per method (+ `sync`/`search`/`sql` commands appended when `get_store(tool_id)` is not None). Single-method tools also accept `m3llmctl <tool> [OPTIONS]` (method optional, defaults to the only one). Every method Command: options generated from `input_schema` (string/int/float/bool flags/json-string for objects-arrays; enums → click.Choice) PLUS the 11 global flags. `--describe` on tool Group (lists methods+descriptions as JSON) and on method Command (prints its JSON Schema). `--stdin` reads the value for the single required string param from stdin. Errors: `ToolError` → stderr JSON (or plain when `--no-color`+tty) via `to_dict()`, exit `exit_code`; click usage errors already exit 2. `--quiet` suppresses stderr hints; `--dry-run` supported on `sync` (prints SyncReport plan without writes) and accepted (no-op + note) elsewhere. `--no-cache` passed into adapter invoke kwargs (adapters may ignore; gardener WeatherCache honors via env M3LLM_GARDENER_CACHE_TTL override to 0 — minimal wiring allowed). `--no-input` errors (exit 2) if a required param is missing instead of prompting; without it, missing required params on a TTY prompt via click.

Module `m3llm_tools/mcp_server.py` (Task 6):

```python
def build_server(manifest: dict | None = None) -> "mcp.server.Server | FastMCP"
def main() -> None    # console_script m3llm-mcp; flags --host (default 0.0.0.0) --port (default 8010)
                      # transport: streamable-http, endpoint /mcp
```

Registration: one MCP tool per MethodSpec; MCP tool name = `spec.method` (collision check across tools — on collision use `spec.id` with `.`→`_`; collisions recorded in a module constant `NAME_OVERRIDES`). Description = spec.description; inputSchema = spec.input_schema (byte-equal — parity proof). Handler: `get_adapter(tool).invoke(...)`; mapping: text→`TextContent`; json→`structuredContent` + TextContent(json.dumps compact); ui-html→UIResource via `mcp_ui_server` if importable, else `EmbeddedResource(TextResourceContents(uri="ui://<spec.id>", mimeType="text/html;profile=mcp-app", text=html))`. `ToolError`→`McpError` with message `f"[exit={code}] {message}"` + data=to_dict(). Status events from emitter → ignored for now (P2.10 deferred; emitter passed so the seam exists).

Root `pyproject.toml` (Task 1):

```toml
[build-system] requires = ["hatchling"] build-backend = "hatchling.build"
[project] name = "m3llm-tools" version = "0.1.0" requires-python = ">=3.12"
dependencies = ["pydantic>=2", "click>=8.1", "typer>=0.12", "rich>=13", "httpx", "mcp>=1.2",
                "fastapi", "python-dotenv", "requests"]
[project.optional-dependencies]
tools = ["curl_cffi", "beautifulsoup4", "feedparser", "python-dateutil", "python-docx",
         "pillow", "python-chess", "openrouteservice", "pygments", "hijridate"]
opt = ["scimesh", "pdfitdown", "mcp-ui-server"]   # aladhan (holiday filter) not on PyPI under referenced names — import stays guarded; kernel injects maghrib_checker (D16)
dev = ["pytest>=8", "pytest-asyncio>=0.24", "pytest-cov", "ruff", "uvicorn"]
[project.scripts] m3llmctl = "m3llm_tools.cli:main" m3llm-mcp = "m3llm_tools.mcp_server:main"
[tool.hatch.build.targets.wheel] packages = ["m3llm_tools"]
[tool.pytest.ini_options] asyncio_mode = "auto"
```

(if bootstrap shows `mcp` unusable on 3.14, pin venv+CI to 3.12 and record in decisions doc — do NOT change repo `.python-version`.)

Filter kernels (Task 3) — file `plugins/functions/<name>/<name>_kernel.py`, zero `open_webui` imports, shell imports kernel and re-exports moved names (preserve `_underscore` aliases so existing internal references and tests keep working):

- `error_handler_kernel.py`: constants `RATE_LIMIT_PATTERNS, RESET_TIME_PATTERN, PROVIDER_UNAVAILABLE_PATTERNS, BAD_REQUEST_PATTERNS, REASONING_FIELDS_TO_STRIP, RATE_LIMIT_MESSAGE, PROVIDER_UNAVAILABLE_MESSAGE, GENERIC_ERROR_MESSAGE`; functions `is_rate_limit_error(x)->bool`, `is_provider_unavailable_error(x)->bool`, `is_bad_request_error(x)->bool`, `is_error_response(x)->bool`, `format_error_message(...)`, `transform_error_body(body, valves)->dict`, `transform_choices(...)`, `extract_content(body)->str`, `strip_reasoning_fields(body)->dict` — signatures mirroring the current private functions exactly (copy bodies, don't rewrite).
- `memory_filter_kernel.py`: `IDENTIFY_SYSTEM_PROMPT`, `count_user_turns(messages)->int`, `should_extract(count, threshold, interval)->bool`, `build_identify_messages(...)`, `build_consolidate_messages(...)`, `async call_litellm(api_url, api_key, model, messages, timeout)->str`, `class MemoryStorePort(Protocol)` (`async list_memories(user_id)->list[dict]`, `async add_memory(user_id, content, mtype)->None`, `get_user_settings(user_id)->dict|None`), `async extract_and_store(messages, user_id, valves, store: MemoryStorePort)`. OWUI ORM usage stays in the shell, which implements `MemoryStorePort`.
- `msa_tunisien_filter_kernel.py`: `MSA_TO_TUNISIAN` (full ~550-entry map moved verbatim), punctuation/boundary machinery, `lookup_with_prefix(token)->str|None`, `replace_exact_words_raw(text)->str`, `replace_exact_words(text)->str` (public name unchanged — gardener imports it), `has_arabic(text)->bool`, `has_unclosed_protection(text)->bool`, `class StreamBuffer` (`feed(chunk:str)->str`, `flush()->str`, batch threshold 50), content/choices traversal helpers `extract_content/set_content/transform_choices/transform_all_assistant_messages` (pure dict walkers). Shell: keeps `Filter` class + `_buf_key`/`__metadata__` mapping + module-level `replace_exact_words` re-export (compat for `plugins/tools/gardener/gardener.py:44`).
- `tunisian_holiday_filter_kernel.py`: `TUNISIAN_HOLIDAYS, INTERNATIONAL_DAYS, RELIGIOUS_HOLIDAYS_HIJRI, HOLIDAY_EMOJI, SUNRISE_HOUR, TUNIS_COORDS`, `get_hijri_date(d)->tuple|None` (hijridate optional), `class GreetingCache` (path injected), `build_greeting(now: datetime, hijri, *, is_maghrib_passed: bool, flags: dict, cache: GreetingCache, user_id: str)->str|None` — Aladhan HTTP call stays in shell behind an injected `async maghrib_checker(coords, date)->bool`.
- `vision_router_kernel.py`: `has_image_content(messages)->bool`, `maybe_rewrite_model(body, *, enabled: bool, vision_model: str)->bool`.

---

### Task 0: Substrate (orchestrator — DONE except venv verify)

Branch `issue-244-p1-core` from merged `issue-244` (f6b085a); spec snapshot saved; venv bootstrap launched (root `.venv`, deps: pytest pytest-asyncio pytest-cov ruff typer click rich pydantic httpx fastapi uvicorn python-dotenv mcp requests curl_cffi beautifulsoup4 feedparser python-dateutil python-docx pillow python-chess openrouteservice pygments hijridate + tolerant: scimesh pdfitdown aladhan-python-api mcp-ui-server).

- [ ] Verify import-check matrix from bootstrap output; if `mcp` FAILs on 3.14 → recreate venv with python3.12 if present, else record `mcp`-degraded mode (Task 6 falls back to in-process parity tests only, MCP server gated by importorskip) and note in decisions doc.
- [ ] Editable-install once Task 1's pyproject exists: `.venv/bin/pip install -e ".[dev,tools]"` (orchestrator runs after Task 1 lands).

### Task 1: Core framework + 3 exemplar adapters (Lane A1)

**Files:**
- Create: `pyproject.toml` (root — content pinned in Contract), `m3llm_tools/__init__.py` (exports `__version__="0.1.0"`), `m3llm_tools/exceptions.py`, `m3llm_tools/settings.py`, `m3llm_tools/manifest.py`, `m3llm_tools/registry.py`, `m3llm_tools/output.py`, `m3llm_tools/adapters/__init__.py`, `m3llm_tools/adapters/overrides.py` (TOOL_META for ALL 18 tools — rungs/output_kinds/exclusions per Contract; static_schemas empty except docx2pdf IF pdfitdown import failed in bootstrap), `m3llm_tools/__main__.py` (alias to cli.main, tolerant of cli absence until Task 4)
- Test: `tests/m3llm_tools/__init__.py`, `tests/m3llm_tools/conftest.py` (repo_root on sys.path; `anyio`/asyncio auto), `test_exceptions.py`, `test_settings.py`, `test_manifest.py`, `test_registry.py`, `test_output.py`

**Interfaces:** Consumes: nothing (first task). Produces: everything in the Contract blocks for exceptions/manifest/registry/settings/output/overrides — Tasks 2,4,5,6 import these EXACT names/signatures.

- [x] Write failing tests first: `test_exceptions.py` (each class → right ExitCode; `to_dict` shape), `test_settings.py` (env override coercion incl. bool `"false"`→False, list via JSON), `test_manifest.py` (docstring parser: Sphinx `:param:` + Google `Args:` fixtures → schemas; MethodSpec.id single-vs-multi rule; determinism: `build_manifest()` twice → equal bytes; excludes dunders/self/private; enum/Literal/Optional/List mapping), `test_registry.py` (scisearch adapter: load, describe, invoke `get_bibtex`-like pure path with monkeypatched HTTP → ToolResult kinds; HTMLResponse→ui-html; ImportError→UpstreamError actionable; 429 text→RateLimitedError), `test_output.py` (auto-JSON non-tty; compact ⊆ full & high-gravity kept; select; csv; bounded 50 + hint on stderr channel; utf-8 Arabic round-trip).
- [x] Run: `.venv/bin/pytest tests/m3llm_tools -x -q` → fail (modules missing).
- [x] Implement the five modules + overrides exactly per Contract. Exemplar tools wired end-to-end: `scisearch` (clean async, multi-method), `flashcards` (ui-html), `career_tunisia` (Rung-3, curl_cffi). Tool modules import via `load_tool_module` namespace path `plugins.tools.<id>.<id>`.
- [x] `tools/manifest.json` NOT emitted yet (Task 2 emits the full 18-tool manifest; partial emission here would churn bytes).
- [x] Tests pass; `ruff check m3llm_tools` clean (line-length default OK).
- [x] Report to orchestrator: files created, test counts, any Contract deviation (deviations must be reported, not silently made).

### Task 2: Remaining 15 adapters + AC-2 + full manifest (Lane A2 — after Task 1)

**Files:**
- Modify: `m3llm_tools/adapters/overrides.py` (per-tool adjustments discovered while wiring), `plugins/tools/openstreetmap/openstreetmap.py:7`, `plugins/tools/football_tunisia/football_tunisia.py:7`, `plugins/tools/visuals_core/visuals_core.py:7` (delete the `required_open_webui_version:` frontmatter line ONLY)
- Create: `tools/manifest.json` (all 18 tools), `tests/m3llm_tools/test_adapters_all.py`, `tests/m3llm_tools/test_ac2_grep.py`

**Interfaces:** Consumes Task 1 Contract. Produces: complete `tools/manifest.json` (Tasks 4/6 read it; CI drift gate diffs it).

- [x] Failing tests: `test_adapters_all.py` — parametrized over 18 ids: `get_adapter(id)` loads; every MethodSpec has non-empty description + valid schema; declared output_kind ∈ OUTPUT_KINDS; tools with `__event_emitter__`/`__event_call__`/`__user__` params invoke through shims without TypeError (use monkeypatched network; for pure-introspection asserts no network needed). `test_ac2_grep.py` — run the AC-2 grep via subprocess, assert zero hits.
- [x] Wire the remaining 15 tools: chitranj (12 methods; HTML pages → ui-html on the HTML-returning ones; 9 HTML methods return `(HTMLResponse, dict)` tuples — Task 1 maps HTML→content, dict→`meta["json_payload"]`, assert that in invoke tests; stockfish TCP absent in test env → invoke tests monkeypatch ChessEngine), diagrams, docx2pdf (pdfitdown IS installed — wire normally; keep static_schemas as contingency only), football_tunisia (13 methods, emitter status events → result.meta), gardener (module-level Valves + `load_from_env`; cross-import of msa works via repo-root sys.path; NOTE Task 3 keeps that import path valid — do not modify gardener), illustration, json2docx, openstreetmap (**15** methods per Task 1 introspection; `__user__`→{} shim; enum params → Choice; `show_map` MUST get a static_schema (its `List[OsmPOI]` param hits the unsupported→object rule — write a proper array-of-object schema by hand); OsmEventEmitter seam left intact), openui (`__event_call__` theme fetch → deny-shim returns `{"action": False}` — verify tolerance and add override note if it crashes), tunisian_ads, tunisian_devoirs, tunisian_islamic_tools, tunisian_news, visuals_core, weather.
- [x] **Fill `ToolMeta.descriptions` for all 22 docstring-less methods** (Task 1 pinned the list in `tests/m3llm_tools/test_manifest.py::KNOWN_EMPTY_DESCRIPTIONS`): tunisian_ads ×5, tunisian_devoirs ×5, tunisian_islamic_tools ×5, visuals_core ×7. Write tight one-line descriptions grounded in each method's code/params (this is NOT the P1.11 rewrite — minimal accurate lines only). Update KNOWN_EMPTY_DESCRIPTIONS to empty (the manifest must have zero empty descriptions) and make `test_adapters_all.py` assert every MethodSpec.description non-empty.
- [x] **scisearch in tests:** set `M3LLM_SCISEARCH_USE_SCIMESH=false` (scimesh is installed in the venv and would spawn a subprocess — see TOOL_META notes).
- [x] **owui-inventory.md correction:** after emitting the manifest, update `doc/migration/owui-inventory.md` method counts to manifest truth (openstreetmap 15, total 99) — replace the census numbers, keep everything else.
- [x] Pre-existing `SyntaxWarning` at plugins/tools/flashcards/flashcards.py:1319 (invalid escapes): fix it (raw-string prefix) as a drive-by — one-line, zero behavior change; note in report.
- [x] Remove the 3 frontmatter lines (AC-2). Verify OWUI-runtime safety: the line is optional metadata (parse_frontmatter only reads title/description) — no other change to those files.
- [x] Emit `tools/manifest.json`; verify `check_manifest()` True twice in a row (byte-identical).
- [x] `.venv/bin/pytest tests/m3llm_tools -q` all green; report method count per tool.

### Task 3: Five filter kernels (Lane C — parallel with Task 1)

**Files:**
- Create: `plugins/functions/error_handler/error_handler_kernel.py`, `plugins/functions/memory_filter/memory_filter_kernel.py`, `plugins/functions/msa_tunisien_filter/msa_tunisien_filter_kernel.py`, `plugins/functions/tunisian_holiday_filter/tunisian_holiday_filter_kernel.py`, `plugins/functions/vision_router/vision_router_kernel.py`
- Modify: the 5 shell modules (`error_handler.py` — BOTH `Inlet` and `Filter` classes delegate; `memory_filter.py`; `msa_tunisien_filter.py`; `tunisian_holiday_filter.py`; `vision_router.py`) — shells keep exact public API, import kernel, re-export moved names with original underscore aliases (`_is_rate_limit_error = is_rate_limit_error` etc.)
- Test: `plugins/functions/<name>/test_<name>_kernel.py` (5 files) + `plugins/functions/test_kernels_purity.py` (AST scan: no `open_webui` Import/ImportFrom nodes in any `*_kernel.py`; AC-3 — lives in Lane C's own scope, NOT under tests/m3llm_tools/)

**Interfaces:** Consumes: nothing from m3llm_tools (kernels are standalone; purity test lives in tests/ but only stdlib+pytest). Produces: kernel modules per Contract; `replace_exact_words` remains importable from `plugins.functions.msa_tunisien_filter.msa_tunisien_filter` (gardener compat).

- [ ] Failing tests first, per kernel (table-driven): error_handler — classification of fixture bodies for each pattern family, strip_reasoning_fields, format messages bilingual constants present; memory_filter — count_user_turns/should_extract scheduling matrix, prompt builders shape, `extract_and_store` against an in-memory fake `MemoryStorePort` with monkeypatched `call_litellm`; msa — known translation pairs (pick 5 from the map incl. a prefix-stripped case وَلل), sacred-region ﴿﴾ preservation, U+2060 watermark strip, `StreamBuffer` batching at 50 chars + per-instance isolation, has_arabic; tunisian_holiday — civil holiday date hit, hijri holiday hit with fake hijri, Friday/morning greeting flags, once-per-day dedupe via GreetingCache(tmp_path), maghrib checker injected fake; vision_router — image part detection nested in history, rewrite once + idempotent, disabled → no rewrite.
- [ ] Run existing shell tests to capture baseline: `.venv/bin/pytest plugins/functions -q` (some may need deps — record failures that pre-date this task and leave them).
- [ ] Extract kernels by MOVING code (not retyping the 2150-line map — use careful cut/paste; the map moves verbatim), rewire shells, keep behavior identical.
- [ ] All kernel tests + purity test green; pre-existing shell tests no worse than baseline; `test_msa_compat`: `from plugins.functions.msa_tunisien_filter.msa_tunisien_filter import replace_exact_words` resolves.

### Task 4: m3llmctl CLI + convention suite + flag proof (Lane B — after Task 1)

**Files:**
- Create: `m3llm_tools/cli.py`, `tests/m3llm_tools/test_cli_conventions.py`, `tests/m3llm_tools/proofs/__init__.py`, `tests/m3llm_tools/proofs/test_flag_proof.py`
- Modify: root `pyproject.toml` ONLY if a dependency is missing (report it; console_scripts already pinned)

**Interfaces:** Consumes: Task 1 registry/manifest/output/exceptions exactly as Contracted (Task 1 report: additive helpers available — `registry.classify_result`, `clear_adapter_cache`, `manifest.manifest_bytes/parse_docstring`; conftest autouse resets the adapter cache; chitranj tuple returns surface as `meta["json_payload"]`; scisearch tests need `M3LLM_SCISEARCH_USE_SCIMESH=false`); `get_store` hook from Task 5 Contract (import guarded: `try: from m3llm_tools.store import get_store except ImportError: get_store = lambda _: None` — so Lane B can run before Lane D lands; final integration verifies the real wiring). Produces: `m3llmctl` console script; `--describe` output = MethodSpec.input_schema JSON (parity proof reads it).

- [ ] Failing tests (click CliRunner + monkeypatched adapters — no network): auto-JSON when piped (is_tty False) vs table when tty; `--json` forces JSON on tty; `--compact` ⊆ full & high-gravity preserved (TC-MIG-003); `--select a,b`; `--csv`; `--quiet` silences stderr hints; `--no-color`; `--stdin` feeds required str param; `--no-input` → exit 2 on missing required instead of prompt; `--yes` → assume_yes into invoke (docx2pdf shim path); `--dry-run` accepted on sync-less tools as documented no-op note; exit-code taxonomy per class (UsageError 2 w/ offending flag named, unknown tool/method → 3, AuthError 4, UpstreamError 5 w/ actionable text, RateLimitedError 7) — TC-MIG-004; bounded output keeps JSON valid + hint on stderr (Review Focus 3); utf-8 Arabic piped (Review Focus 1); bad enum → exit 2 naming flag + allowed values (Review Focus 4); `--describe` on method == manifest schema; single-method tool callable without method name.
- [ ] Flag proof (AC-6a): introspect every click Command's params; assert the 11 global flags present on every method command; assert each global flag name appears in cli.py's handling code (source-introspection: `inspect.getsource` contains the dest name) — dead flags fail the build.
- [ ] Implement `build_app`/`main` per Contract; help texts in English, one line each; root `--version`.
- [ ] Green: `.venv/bin/pytest tests/m3llm_tools/test_cli_conventions.py tests/m3llm_tools/proofs -q`; smoke: `.venv/bin/m3llmctl --help`, `.venv/bin/m3llmctl scisearch --describe` (after editable install).

### Task 5: Store framework + career_tunisia exemplar + pipeline proof (Lane D — after Task 1)

**Files:**
- Create: `m3llm_tools/store.py`, `m3llm_tools/stores/__init__.py` (registry `get_store`), `m3llm_tools/stores/career_tunisia.py`, `tests/m3llm_tools/test_store_framework.py`, `tests/m3llm_tools/test_store_career_tunisia.py`, `tests/m3llm_tools/proofs/test_pipeline_proof.py`, `tests/fixtures/career_tunisia_jobs.json` (~12 realistic rows across ≥3 boards)
- Modify: `m3llm_tools/adapters/overrides.py` — set `has_store` metadata for career_tunisia ONLY (coordinate: Task 2 owns this file earlier; Lane D edits after Task 2 merges into the branch, or appends via a separate constant `STORE_TOOLS = ("career_tunisia",)` in `stores/__init__.py` if overrides.py is mid-flight — prefer the constant to avoid write conflicts; manifest's `has_store` reads it).

**Interfaces:** Consumes: Task 1 Contract; produces `store.py` exactly as Contracted (CLI Task 4 wires sync/search/sql through `get_store`).

- [x] Failing tests: framework — initialize idempotent, user_version set, upsert insert/update counts by UNIQUE key, search FTS5 MATCH + column filters + limit/offset, `sql` SELECT-only guard (UPDATE → UsageError exit 2), store_dir env override; career_tunisia — fixture sync → search "développeur Tunis" returns seeded row; incremental cursor: second sync with overlapping fixture inserts 0 duplicates (TC-MIG-007 shape); AC-11: monkeypatch `socket.socket` to raise, then `sync(FixtureProvider)` + `search` succeed fully offline; pipeline proof (AC-6b): for every store class in registry — every table it CREATEs appears in ≥1 INSERT/UPSERT path and ≥1 SELECT path (static source scan + functional roundtrip).
- [x] Implement per Contract; LiveProvider: reuse plugin scrapers via `load_tool_module("career_tunisia")` — call `Tools()._scrape_<board>` per enabled board, normalize to `jobs` columns (title, company, location, board, posted_date ISO, url, fetched_at UTC); network failures per board → skipped with warning, not fatal (partial sync OK).
- [x] Green; `m3llmctl career_tunisia sync --dry-run` + `search` work through Task 4's hook once both land (integration verifies).

### Task 6: m3llm-mcp server + parity proof (Lane E — after Task 1)

**Files:**
- Create: `m3llm_tools/mcp_server.py`, `tests/m3llm_tools/test_mcp_registration.py`, `tests/m3llm_tools/test_mcp_output_kinds.py`, `tests/m3llm_tools/test_mcp_errors.py`, `tests/m3llm_tools/proofs/test_parity_proof.py`

**Interfaces:** Consumes: Task 1 Contract + `tools/manifest.json` (Task 2 — emitted, all 18 tools, zero empty descriptions; chitranj tuple returns surface as `meta["json_payload"]` which the MCP json-mapping must also emit as structuredContent when kind is ui-html; `mcp-ui-server` IS installed — use it as primary path, keep EmbeddedResource fallback tested via monkeypatched importability). Produces: `m3llm-mcp` console script (streamable-http :8010/mcp).

- [ ] Failing tests (in-process, no sockets): registration — `list_tools()` ids/descriptions/inputSchemas byte-equal to manifest MethodSpecs (AC-6c parity, together with CLI `--describe` equality: parity proof compares all three surfaces); name-collision policy honored; output kinds — fake adapter returns text/json/ui-html → TextContent / structuredContent+Text / UIResource-or-EmbeddedResource with mimeType `text/html;profile=mcp-app` (TC-MIG-005); errors — each ToolError class → McpError carrying `[exit=N]` + data dict (taxonomy identical to CLI).
- [ ] Implement with `mcp` SDK (prefer `FastMCP` + `mcp.run(transport="streamable-http")` if the installed SDK version supports it — check `mcp` version at task start; else low-level `Server` + `streamable_http_app()`). `mcp_ui_server` used when importable (bootstrap matrix decides), EmbeddedResource fallback otherwise — both paths tested via monkeypatched importability.
- [ ] Green; smoke: `.venv/bin/m3llm-mcp --help` exits 0 (does not bind).

### Task 7: Docs, CI gate, LibreChat skeletons (Lane F — parallel, after Task 1 contract frozen)

**Files:**
- Create: `doc/migration/test-cases.md`, `doc/migration/porting-matrix.md`, `doc/migration/owui-inventory.md`, `doc/migration/decisions-p1-core.md`, `librechat/librechat.yaml`, `librechat/docker-compose.librechat.yml`, `librechat/Dockerfile.m3llm-tools`, `librechat/README.md`, `.github/workflows/migration.yml`
- Modify: NOTHING else. (Do not touch AGENTS.md — it is the Boucle engine guide; AC-21 satisfied via PR description statement.)

**Content pins:**
- `test-cases.md`: TC-MIG-001…011 from the issue's Testing section, Given/When/Then format (repo convention `docs/test-cases/facebook-sso.md`), each with **Status: automated (test path) | deferred (reason)**. 001→test_adapters_all (scisearch parity vs recorded fixture, no LLM host), 002→test_cli_conventions piped/tty, 003→compact subset, 004→exit codes, 005→test_mcp_output_kinds, 006→deferred (customUserVars bucket empty per P2.4b analysis — document), 007/AC-11→test_store_career_tunisia offline, 008/009→deferred to P2.6/P2.7 shims, 010→deferred to P3.1, 011→deferred to P3.2.
- `porting-matrix.md` (P2.1/AC-12): every component row — 19 tools (18 → m3llm_tools adapters + entrypoints; sub_agent → LibreChat native subagents, dropped), 5 filters (→ kernels + LibreChat dispositions per issue P2.1: error_handler→typed errors, msa→proxy shim P2.7, holiday→always-apply skill, vision_router→LiteLLM config, memory_filter→LibreChat User Memory via MemoryStorePort), 13 skills (plugins/skills/*.md → LibreChat SKILL.md frontmatter conversion — mapping table), knowledge/+oikb→RAG API ingestion P3.4, SYSTEM_PROMPT→per-agent Instructions, STT→whisper shim P2.6, LiteLLM→custom endpoint, brand→style.css+tailwind rebuild, auth→Supabase OIDC bridge, Valves→env (all global; customUserVars bucket empty — P2.4b verdict recorded), Rich-UI→mcp-ui UIResource.
- `owui-inventory.md`: salvaged P1.12 inventory — 19 tools (with per-tool method counts from the explorer census: career_tunisia 3, chitranj 12, diagrams 1, docx2pdf 2, flashcards 1, football_tunisia 13, gardener 4, illustration 1, json2docx 2, openstreetmap 14, openui 1, scisearch 7, tunisian_ads 8, tunisian_devoirs 7, tunisian_islamic_tools 5, tunisian_news 6, visuals_core 10, weather 1, sub_agent 2-excluded), 5 filters, 13 skills, source-of-truth note → tools/manifest.json.
- `decisions-p1-core.md`: copy the FULL D-log (D1–D13) from `docs/superpowers/specs/2026-11-02-librechat-p1-core-design.md` + append: D14 removal of 3 `required_open_webui_version` frontmatter lines to satisfy AC-2 grep-as-written (optional metadata; zero runtime effect — `parse_frontmatter` only reads title/description), D15 manifest unit = tool method (~97 entries) because OWUI exposes each public method as an individual callable tool, D16 customUserVars bucket empty (all Valves are global config → single `m3llm-tools-shared` MCP entry suffices; user-level reconnect cost avoided — this is the P2.4b verdict, recorded early).
- `librechat/librechat.yaml` (SKELETON, header comment "UNVALIDATED — P2.4 skeleton"): LiteLLM custom endpoint (openAI-compatible, baseURL `http://litellm:4000/v1`, apiKey `${LITELLM_MASTER_KEY}`, models m3llm/m3llm-vision/namoos/kharbech per litellm/config-litellm.yaml), `mcpServers.m3llm-tools-shared` (type streamable-http, url `http://m3llm-tools:8010/mcp`, allowedDomains []), `speech.stt.openai.url` placeholder → whisper shim (P2.6), interface permissions, `OPENID_*` env placeholders pointing at Supabase GoTrue, agents section stub (m3llm-general instructions ← config/SYSTEM_PROMPT.md).
- `librechat/docker-compose.librechat.yml` (SKELETON): services api (ghcr.io/danny-avila/librechat:latest), mongodb (mongo), meilisearch, vectordb (ankane/pgvector), rag_api, m3llm-tools (build: Dockerfile.m3llm-tools, context repo root, volume m3llm-stores → /data, env M3LLM_STORE_DIR=/data), whisper-shim COMMENTED placeholder; external networks note for m3llm-net/shared-net/supabase_default reuse (caddy/litellm/redis/searxng/stockfish stay in the existing compose).
- `librechat/Dockerfile.m3llm-tools`: python:3.12-slim (or bootstrap-validated version), copy repo, `pip install -e ".[tools]"`, EXPOSE 8010, CMD `m3llm-mcp --host 0.0.0.0 --port 8010`.
- `.github/workflows/migration.yml`: name migration; on pull_request + push(main) with paths `m3llm_tools/** plugins/** tools/** tests/** librechat/** .github/workflows/migration.yml pyproject.toml doc/migration/**`; concurrency cancel-in-progress; jobs: `ac2-grep` (checkout + run the grep, fail on hits), `tests` (setup-python `3.14`, pip install -e ".[dev,tools,opt]", `pytest tests/m3llm_tools -q -m "not integration"`, `pytest plugins/functions -q -k "kernel or purity or compat"`), `manifest-drift` (install, `python -m m3llm_tools.manifest --check`).

### Task 8: Integration & ship (orchestrator — after all lanes)

- [ ] `.venv/bin/pip install -e ".[dev,tools]"`; full run: `.venv/bin/pytest tests/m3llm_tools -q -m "not integration"` + `.venv/bin/pytest plugins/functions -q -k "kernel or compat"`; fix reconciliations (interface drift between lanes lands here).
- [ ] CLI↔store wiring check: `m3llmctl career_tunisia sync --dry-run --provider fixture` path exists; regenerate `tools/manifest.json`; `python -m m3llm_tools.manifest --check` byte-identical.
- [ ] Coverage: `pytest --cov=m3llm_tools --cov-report=term` ≥80% on new code (record number; add tests if short).
- [ ] Ruff clean; commit per lane-group (conventional, no `[skip ci]` on the final commit so the new migration workflow runs on the PR); push `issue-244-p1-core`.
- [ ] Open PR: head `issue-244-p1-core`, **base `issue-244`** (stacked; note retarget-to-main after #246 merges), body: scope table (tasks P1.2/P1.4/P1.5/P1.6-exemplar/P1.7/P2.2-min + ACs 2,3,5,6,7,11,12 + TC-MIG statuses), decisions summary, "Part of #244" (NO auto-close keyword), AC-21 statement (AGENTS.md untouched because it is now the Boucle engine guide; inventory moved to owui-inventory.md + manifest).
- [ ] Comment on issue #244: one harness-session report (branch, PR link, delivered ACs, deferred list). No labels, no assignees.
- [ ] Final user-facing summary + decisions recap.
