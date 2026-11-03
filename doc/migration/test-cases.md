# Migration Test Cases — TC-MIG-NNN (Issue #244)

Covers the OpenWebUI→LibreChat migration test cases pinned in the issue's
Testing Requirements section. Format follows the repo convention
(`docs/test-cases/facebook-sso.md`): **Given/When/Then**, each case carrying a
**Status** line — `automated` (with the test path that proves it) or `deferred`
(with the reason and the phase that owns it).

> **Rule:** every TC-MIG case MUST be either automated in CI or explicitly
> deferred with a named owner phase. A case MUST NEVER silently disappear from
> this document — deferred cases are re-activated when their phase lands.

Related documents:
[porting-matrix.md](porting-matrix.md) ·
[owui-inventory.md](owui-inventory.md) ·
[decisions-p1-core.md](decisions-p1-core.md) ·
[coupling-audit.md](coupling-audit.md) ·
[tool-rungs.md](tool-rungs.md)

## Legend

- **TC-MIG-###** — migration test case IDs (from issue #244, Testing Requirements)
- **AC-#** — acceptance criterion from issue #244 that the case supports
- Status vocabulary: `automated → <test path>` | `deferred → <reason> (<phase>)`

---

## 1. CLI / core parity (Phase 1 — automated now)

### TC-MIG-001 — `m3llmctl scisearch` returns the same payload as the OWUI tool (AC-9)
**Given** a recorded fixture of upstream scisearch responses (OpenAlex/arXiv/Semantic
Scholar/PubMed) and no LLM host in the loop
**When** the scisearch adapter is invoked through the registry with monkeypatched
HTTP returning the fixture
**Then** the `ToolResult` payload matches the OWUI tool's output for the same fixture query.
**And** no LibreChat instance and no network are required.
**Status:** automated → `tests/m3llm_tools/test_adapters_all.py` (scisearch parity vs
recorded fixture; the same adapter path is exercised by `tests/m3llm_tools/test_registry.py`).

### TC-MIG-002 — Piped output is JSON; TTY output is a table
**Given** any `m3llmctl <tool> <method>` invocation
**When** stdout is NOT a TTY (piped, e.g. `m3llmctl tunisian_news fetch | jq`)
**Then** the output is valid UTF-8 JSON with no `--json` flag needed.
**And** Arabic content is never mojibake nor ASCII-escaped.
**When** stdout IS a TTY and the result kind is `json`
**Then** the output is a rich table instead.
**Status:** automated → `tests/m3llm_tools/test_cli_conventions.py` (piped/tty rendering
incl. `test_piped_json_preserves_utf8`).

### TC-MIG-003 — `--compact` is a strict subset preserving high-gravity fields
**Given** a full JSON result from any tool
**When** the same command runs with `--compact`
**Then** every key present in the compact output is present in the full output (subset).
**And** no non-empty scalar depth-1 key is dropped except the excluded set
`{raw, debug, meta, html, content_raw}`; strings longer than the compact limit are
truncated with `…`, never removed.
**Status:** automated → `tests/m3llm_tools/test_cli_conventions.py` (compact-subset +
high-gravity preservation; core guarantee also pinned in `tests/m3llm_tools/test_output.py`).

### TC-MIG-004 — Typed exit codes + actionable error messages
**Given** the exit-code taxonomy `0` success, `2` usage, `3` not found, `4` auth,
`5` upstream API, `7` rate limited
**When** each error class is triggered (bad enum value, unknown tool/method, 401/403
upstream, network failure, 429)
**Then** the CLI exits with the matching typed code.
**And** the error message names the offending flag and the allowed values (usage errors)
or the tool and the upstream cause (upstream errors) — never a bare traceback.
**Status:** automated → `tests/m3llm_tools/test_cli_conventions.py` (exit-code taxonomy +
error-shape tests incl. `test_bad_enum_usage_error_names_flag`).

---

## 2. MCP surface (Phase 1 — automated now)

### TC-MIG-005 — `ui-html` tools emit a valid `UIResource` over MCP and the same HTML on CLI stdout
**Given** a tool whose manifest `output_kind` is `ui-html` (e.g. `flashcards`,
`openui`, `diagrams`)
**When** the method is invoked through `m3llm-mcp`
**Then** the result is an mcp-ui `UIResource` (or, when `mcp_ui_server` is not
importable, an `EmbeddedResource` with `mimeType: text/html;profile=mcp-app`).
**And** the identical HTML string is what `m3llmctl` prints on stdout.
**Status:** automated → `tests/m3llm_tools/test_mcp_output_kinds.py` (all three output
kinds; both UIResource and EmbeddedResource paths via monkeypatched importability).

### TC-MIG-006 — A `customUserVar` reaches the tool and never appears in a process argument list
**Given** an MCP server entry carrying `customUserVars`
**When** a user sets the variable and the tool is invoked
**Then** the value reaches the tool via headers/env interpolation (`{{VAR}}` syntax),
never via `argv`.
**Status:** deferred → the `customUserVars` bucket is **empty**: the P2.4b audit found
every Valve in all 18 portable tools is global deployment configuration, not a per-user
credential (verdict recorded as D16 in
[decisions-p1-core.md](decisions-p1-core.md)). A single shared `m3llm-tools-shared`
server entry with container env covers all tools; no user-scoped entry exists to test.
Re-activate only if a future tool introduces a genuine per-user secret.

---

## 3. Stores (Phase 1 — automated now)

### TC-MIG-007 — Rung-3 `sync` then offline `search` (AC-11)
**Given** the `career_tunisia` Rung-3 store (SQLite + FTS5, schema per
[tool-rungs.md](tool-rungs.md) §3.1) and a fixture provider (~12 rows across ≥3 boards)
**When** `sync` runs and then `search` runs with the network disabled (socket monkeypatched
to raise)
**Then** `sync` reports fetched/inserted counts and a monotonic cursor; a second
overlapping sync inserts 0 duplicates (incremental cursor).
**And** `search` returns the seeded rows fully offline.
**Status:** automated → `tests/m3llm_tools/test_store_career_tunisia.py` (fixture sync →
offline search, incremental-cursor test) + `tests/m3llm_tools/test_store_framework.py`.

---

## 4. Shims and cutover (Phase 2/3 — deferred)

### TC-MIG-008 — msa_tunisien_filter shim translates MSA→Tunisian on both paths (AC-15)
**Given** the proxy/middleware shim in front of LibreChat (P2.7) applying the
~550-entry MSA→Tunisian map to every message, input and output
**When** a fixture MSA message passes through the shim on either path
**Then** known map entries are translated, sacred-region ﴿﴾ spans are preserved, and
stream chunks are batched correctly across the stream boundary.
**Status:** deferred → P2.7 builds the shim (no LibreChat per-message hook exists; no
prior art upstream). The translation logic itself is already automated at kernel level:
`plugins/functions/msa_tunisien_filter/test_msa_tunisien_filter_kernel.py` (pure map,
StreamBuffer batching, protection spans) — what is deferred is the proxy integration,
not the logic.

### TC-MIG-009 — faster-whisper shim transcribes Arabic dialectal audio at the OWUI baseline (AC-14)
**Given** the OpenAI-compatible FastAPI shim wrapping `models/whisper-small-ar-ct2/`
and exposing `/v1/audio/transcriptions` (P2.6), wired via `speech.stt.openai.url`
**When** fixture Tunisian-Arabic audio is posted to the shim
**Then** transcription word-accuracy is ≥95% of the OWUI in-process baseline
(`WHISPER_BEAM_SIZE`/`CPU_THREADS`/`NUM_WORKERS` honored on the shim side).
**Status:** deferred → P2.6 prototypes the shim; the LibreChat-side config placeholder
already exists in `librechat/librechat.yaml` (`speech.stt.openai.url`) but is UNVALIDATED.

### TC-MIG-010 — Chat-history migration preserves message tree, timestamps, attachment refs (AC-16)
**Given** a fixture OWUI SQLite DB (`open-webui-data` chat JSON blobs)
**When** the P3.1 migration script reconstructs the message tree (parent/child ids) and
writes LibreChat `Conversation`/`Message` documents (or importer-expected
`conversations.json`)
**Then** the tree structure, timestamps, and attachment references survive the round-trip.
**Status:** deferred → P3.1 owns the migration script; LibreChat's importer supports only
ChatGPT/Claude/ChatbotUI v1, so the OWUI path is custom code that does not exist yet.

### TC-MIG-011 — Supabase OIDC login with the correct role/group (AC-18)
**Given** the LibreChat OIDC bridge configured with `OPENID_*` env pointing at Supabase
GoTrue (JWT issuer/audience matching the Supabase config)
**When** an existing m3llm.cafe user logs in via the bridge for the first time
**Then** LibreChat creates the user record, and free/Prestige gating maps to LibreChat
roles/groups.
**Status:** deferred → P3.2 (users are not migrated; they keep logging in through
Supabase). Env placeholders exist in `librechat/docker-compose.librechat.yml`; the bridge
is UNVALIDATED until P3.2.

---

## Verification Plan

| Test | Method | When |
|---|---|---|
| TC-MIG-001…005, 007 | pytest via `.github/workflows/migration.yml` (`tests` job) | Every PR / push to main |
| TC-MIG-006 | Not runnable — empty `customUserVars` bucket (D16) | Re-open only if a per-user secret appears |
| TC-MIG-008 | Kernel tests now (`pytest plugins/functions -k kernel`); shim E2E in P2.7 | Kernel: every PR · Shim: P2.7 |
| TC-MIG-009 | Local repro + unit test against the shim | P2.6 |
| TC-MIG-010 | Unit test on fixture OWUI SQLite DB | P3.1 |
| TC-MIG-011 | Local repro against Supabase GoTrue | P3.2 |
