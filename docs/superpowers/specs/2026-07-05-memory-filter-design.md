# m3llm Memory Filter — Design Spec

**Date:** 2026-07-05
**Status:** Draft (pending user review)
**Author:** m3llm

## 1. Goal

Add a memory feature to m3llm that remembers user interests, language, location, and learning progress across chats. The feature is implemented as an OpenWebUI **Filter** plugin that:

- Extracts durable facts about the user from conversation (in `outlet`).
- Stores them in OpenWebUI's native per-user memory store via the REST API (`/api/v1/memories/`).
- Relies on OpenWebUI's native context injection (`ENABLE_MEMORY_SYSTEM_CONTEXT`) to surface memories to the model each turn — the filter does **not** inject memories itself.
- Only triggers extraction at the **Xth interaction** of a chat (default 3rd, counting the prompt suggestion as the 1st), then periodically thereafter.
- Extracts **all personal data** about the user: identity, contact, demographics, language, location, interests, professional background/career path, education, skills, goals, preferences, and answers to any personal questions the user has shared — not just interests/language/location/progress.

## 2. Non-goals

- No separate storage backend (no Supabase table, no JSON file). We reuse OpenWebUI's native memory DB.
- No custom injection logic in `inlet`. Native OWUI injection handles surfacing.
- No new UI. Users manage memories via OpenWebUI's Settings > Personalization > Memory.
- No autonomous memory tools (add_memory/update_memory as model tool calls). Extraction is filter-driven via an LLM call in `outlet`, not model-driven.

## 3. Background

### OpenWebUI native memory
- Per-user DB storage. Memory has `type` (`user` | `context`) and optional `path` (hierarchical grouping).
- REST API at `/api/v1/memories/`: `add_memory`, `query_memory`, `get_memories`, `delete_memory_by_id` (confirmed endpoints).
- `ENABLE_MEMORY_SYSTEM_CONTEXT` (default on) injects stored memories into model system context every turn.
- `ENABLE_MEMORY_BACKGROUND_REVIEW` (default off) — we do **not** rely on this; our filter is the review mechanism.
- `MEMORIES_USER_CHAR_LIMIT` / `MEMORIES_CONTEXT_CHAR_LIMIT` (default 2000 each) cap injection size.

### rollecode/open-webui-memory (v3.2.5) — inspiration
- Filter with `inlet` (inject) + `outlet` (extract+store). Imports OWUI internals directly (in-process).
- Two LLM prompts: IDENTIFY (extract new facts from latest user msg) + CONSOLIDATE (dedupe/merge).
- Runs on every assistant response. We diverge: trigger only at Nth interaction + periodic.

### m3llm filter conventions
- `class Filter` with `class Valves(BaseModel)`, `__init__` sets `self.valves`, `self.toggle = True`.
- Async `inlet`/`stream`/`outlet` methods. Kwargs: `__user__`, `__metadata__`, `__event_emitter__`.
- Module docstring header: `title`, `description`, `Version`.
- Errors route through `error_handler` pattern (emit enriched events).
- Sync: add filter id to `M3LLM_REQUIRED_FILTER_IDS` in `scripts/sync_plugins.py` (line 1604). `assign_filters_to_models` auto-assigns to all workspace models. `ensure_function_active_and_global` activates + makes global.

## 4. Architecture

### Plugin location
`plugins/functions/memory_filter/memory_filter.py` + `__init__.py` re-exporting `Filter`.

### Components

```
memory_filter/
├── __init__.py            # re-export Filter
├── memory_filter.py       # Filter class + Valves + prompts + HTTP client
├── test_unit.py           # unit tests (Valves, counting, prompt building, HTTP mocking)
└── test_integration.py    # integration tests (outlet flow with mocked OWUI API)
```

### Data flow

```
User sends message N
  → inlet: no-op (native OWUI injection surfaces memories)
  → model generates response
  → outlet:
      1. Check interaction count for this chat (from __metadata__ / messages length)
      2. If count < trigger_threshold: return (no extraction)
      3. If count == trigger_threshold OR (count > threshold AND count % review_interval == 0):
         a. Fetch existing memories via GET /api/v1/memories/ (user's token)
         b. Build IDENTIFY prompt from last N user messages
         c. Call LLM (LiteLLM proxy) → candidate facts (list[str])
         d. CONSOLIDATE: dedupe candidates against existing memories
         e. POST new memories via /api/v1/memories/ (type=user)
      4. Emit status event (optional, via __event_emitter__)
```

### Interaction counting

OpenWebUI passes `body` to `outlet` with `body["messages"]` = full conversation history (user + assistant turns). The count of **user** messages = number of user turns so far.

**Definition of "Xth interaction":** the prompt suggestion clicked by the user counts as the 1st interaction. Since the prompt suggestion becomes the first user message in the chat, `len([m for m in messages if m["role"] == "user"])` already counts it as 1. So:
- 1st interaction = prompt suggestion (count=1)
- 2nd = first follow-up (count=2)
- 3rd = second follow-up (count=3) ← default trigger

`trigger_threshold` valve default = 3. `review_interval` valve default = 5 (re-extract every 5 user turns after the first trigger).

### Storage via REST API

The filter calls OpenWebUI's memory REST API using the user's session token. The token is available in `__metadata__` (OpenWebUI injects `__metadata__["token"]` or via `__user__` — need to confirm exact key; rollecode uses in-process imports, but we use HTTP). 

**Token access:** OpenWebUI filters receive `__user__` (dict with user info) and `__metadata__` (dict with session/chat metadata). The user's JWT is not directly exposed to filters by default. **Resolution:** the filter authenticates to the memory API using a **service admin token** configured in Valves (`admin_token`), scoped to write memories on behalf of users. The `user.id` from `__user__` is passed as the target user in the API call. *(If OWUI supports user-token passthrough in filters, we use that instead — to confirm during implementation.)*

### LLM call for extraction

Uses LiteLLM proxy (same as m3llm model). Valves: `litellm_api_url`, `litellm_api_key`, `extraction_model` (default `m3llm` — the workspace model itself, reused for extraction so no separate model billing). Uses `aiohttp` for async HTTP (non-blocking, matches rollecode pattern).

### Prompts

**IDENTIFY_MEMORIES_PROMPT** — system prompt instructing the LLM to:
- Extract **all durable personal data** about the user: identity (name, nickname), contact info, demographics (age, gender), language preferences, location (city, country, region), interests and hobbies, professional background and career path, education, skills, learning progress, stated goals and ongoing projects, preferences (food, style, tools), and any answers the user has shared to personal questions (parcours pro, background, etc.).
- Ignore ephemeral/task-specific requests ("remember to remind me tomorrow" = skip).
- Translate non-English/non-French facts to English for storage consistency.
- Return a JSON array of strings (one fact per item). Empty array if nothing durable.

**CONSOLIDATE_PROMPT** — given existing memories + new candidates:
- Dedupe (same fact stated differently → keep one).
- Resolve conflicts (latest wins).
- Return final list to store.

### Valves

```python
class Valves(BaseModel):
    enabled: bool = Field(default=True, description="Enable memory extraction")
    trigger_threshold: int = Field(default=3, description="User-turn count at which extraction first triggers (prompt suggestion = 1st)")
    review_interval: int = Field(default=5, description="After first trigger, re-extract every N user turns")
    messages_to_consider: int = Field(default=4, description="Last N messages to scan for new facts")
    openwebui_url: str = Field(default="http://localhost:8080", description="OpenWebUI base URL for memory API")
    admin_token: str = Field(default="", description="Admin token for memory API writes")
    litellm_api_url: str = Field(default="http://litellm:4000", description="LiteLLM proxy URL")
    litellm_api_key: str = Field(default="", description="LiteLLM API key")
    extraction_model: str = Field(default="m3llm", description="Modèle pour l'extraction de mémoire (défaut: m3llm, le workspace model)")
    max_memories: int = Field(default=100, description="Cap on stored memories per user")
    priority: int = Field(default=15, description="Filter priority")
```

### Error handling

All user-facing errors route through the `error_handler` filter pattern (emit enriched events via `__event_emitter__`). Extraction failures are **non-fatal**: the filter logs/emits a status warning but never blocks the chat response. Memory extraction is best-effort.

## 5. Sync integration

In `scripts/sync_plugins.py`:
- Add `"memory_filter"` to `M3LLM_REQUIRED_FILTER_IDS` (line 1604).
- The existing `main()` flow auto-discovers the plugin, upserts it, activates + makes global, and `assign_filters_to_models` assigns it to all workspace models.

No changes to `M3LLM_REQUIRED_TOOL_IDS` (this is a filter, not a tool).

## 6. Testing

Following the `tunisian_holiday_filter` test pattern:

**`test_unit.py`:**
- `TestValves`: defaults, custom values.
- `TestFilterInit`: `self.valves`, `self.toggle`.
- `TestInteractionCount`: counting user messages, threshold logic, interval logic (mock messages list).
- `TestPromptBuilding`: IDENTIFY prompt includes last N messages, CONSOLIDATE includes existing memories.
- `TestExtractionHttp`: mock `aiohttp`/`requests` — LLM returns candidate list, OWUI API receives POST.
- `TestConsolidation`: dedupe logic with mocked existing memories.

**`test_integration.py`:**
- Full `outlet` flow with mocked OWUI memory API + mocked LLM. Verify: below threshold = no calls; at threshold = extraction + storage; at threshold+interval = re-extraction.

## 7. Open questions (to resolve during implementation)

1. **User token for memory API:** Confirm whether OpenWebUI filters can call `/api/v1/memories/` with the user's session token (passthrough) or require an admin token. If admin token: the filter writes memories `on behalf of` the user by passing `user.id`. *(Implementation will check `__metadata__` keys and OWUI source.)*
2. **`ENABLE_MEMORY_SYSTEM_CONTEXT` state in prod:** Confirm it's enabled in the deployed OWUI instance so native injection works. If disabled, the filter still stores memories (useful via Settings UI) but they won't auto-inject — we'd add a valve to optionally inject in `inlet` as fallback.
3. **Extraction model choice:** `gpt-4o-mini` default; may switch to a local model via LiteLLM if cost/latency matters.

## 8. Out of scope (YAGNI)

- Memory editing UI (use OWUI native Settings).
- Memory categories as typed fields (use OWUI's `type` + `path`).
- Cross-user memory sharing.
- Memory export/import.
- Background review via `ENABLE_MEMORY_BACKGROUND_REVIEW` (our filter replaces this).