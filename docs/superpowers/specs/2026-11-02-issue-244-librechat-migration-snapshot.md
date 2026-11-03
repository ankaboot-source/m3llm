# Spec snapshot — GitHub issue #244 (fetched 2026-11-02)

> Source: https://github.com/ankaboot-source/m3llm/issues/244 — labels: autonomous, approved.
> This is a verbatim snapshot of the issue body for offline reference. The issue remains the source of truth.

---

## Summary

Plan and execute a 3-phase migration of the m3llm platform from OpenWebUI (OWUI) to LibreChat, motivated by OWUI's restrictive branding-clause license (Modified BSD-3 + branding protection, not OSI-approved). LibreChat is MIT-licensed, eliminating compliance exposure for the rebranded public deployment at m3llm.cafe.

**Revision (this version):** the tool layer is rebuilt as an **agent-native CLI**, following the CLI Printing Press doctrine (`printingpress.dev`, MIT). One shared Python core, two thin entrypoints over it: `m3llmctl` (CLI, for shell agents / CI / cron) and `m3llm-mcp` (MCP server, for LibreChat). No subprocess bridge, no duplicated logic.

## Motivation

OpenWebUI ≥ v0.6.6 ships under a Modified BSD-3 license with a branding protection clause: rebranding for a public multi-user deployment is only compliant if the deployment stays ≤50 users per 30-day window, obtains substantive-contributor written permission, or purchases an enterprise license. m3llm.cafe is a rebranded public deployment — ongoing compliance exposure.

LibreChat (MIT, OSI-approved, no CLA) permits unlimited rebranding, commercial use, and derivative redistribution.

## Tool interface strategy

### Constraint (fact)

LibreChat exposes exactly two extension points for custom tools: `mcpServers` in `librechat.yaml` (transports `stdio`, `sse`, `websocket`, `streamable-http`) and `actions` (OpenAPI over HTTP). No shell tool, no plugin API. A CLI binary is therefore not callable by LibreChat; an MCP surface is mandatory for the end-user product.

### Doctrine adopted (source: cli-printing-press README, MIT)

The Printing Press generates, from one spec, a Cobra CLI (`<api>-pp-cli`) and an MCP server (`<api>-pp-mcp`) sharing `internal/client`, `internal/store` and auth — two binaries, zero code duplication. Shell agents use the CLI; IDE agents use MCP. m3llm adopts that shape.

```
m3llm_tools/                  # shared core — pure Python, no host imports
  ├── <tool>.py               # the logic (already OWUI-free for 18/19 tools)
  ├── store.py                # SQLite + FTS5, for corpus-backed tools only
  └── manifest.py             # single source of truth: name, schema, output kind, env
        │
        ├── m3llmctl          # console_script — Cobra-equivalent (Typer)
        └── m3llm-mcp         # MCP server (streamable-http), imports the same functions
```

The MCP server **imports** the tool functions; it does not shell out. This is the correction the Printing Press forces on the previous draft: a generic CLI→MCP subprocess bridge pays a process spawn on every call, loses typed errors in translation, and becomes a single point of failure for the whole tool layer. Two entrypoints over one library has none of those properties.

`m3llm-mcp` runs in its own container (`m3llm-tools`, `:8010/mcp`) with the Python dependency tree installed, declared in `mcpSettings.allowedDomains`. `stdio` is rejected: it would require installing curl_cffi, json2docx and the rest inside LibreChat's `api` container.

### Agent-native CLI conventions (adopted verbatim)

Every command:

- Flags: `--json`, `--select`, `--compact`, `--csv`, `--quiet`, `--dry-run`, `--stdin`, `--no-input`, `--yes`, `--no-cache`, `--no-color`
- Auto-JSON when stdout is not a TTY — no `--json` needed when piped
- `--compact` returns high-gravity fields only (the press reports 60–80% token reduction on its own output; **unverified for m3llm** — AC-8 measures it on our payloads)
- Typed exit codes: `0` success, `2` usage, `3` not found, `4` auth, `5` upstream API, `7` rate limited. Agents self-correct in one retry without parsing error text.
- Actionable errors naming the offending flag, the correct usage pattern, and the command path
- Bounded list output with an explicit narrowing hint

### Rung classification (adopted selectively)

The press's creativity ladder: (1) API wrapper commands, (2) output formatting, (3) local persistence — `sync`, `search`, `export`, (4) domain analytics — `stale`, `orphans`, (5) behavioral insights — `health`, `similar`, `trends`.

**Rungs 1–2 apply to all 18 tools.** They are the conventions above and cost almost nothing.

**Rungs 3–5 apply only where a corpus exists.** A local SQLite mirror with FTS5 beats a remote call when there is something to mirror. Candidates: `career_tunisia` (job listings scraped from tunisietravail.net — sync + offline search + `stale` is a real gain), `scisearch` (paper results, cacheable), the `knowledge/` corpus (already served by RAG/PGVector — do not duplicate it in SQLite). Generators — flashcards, openui, visuals_core, chitranj — have no corpus; a data layer there is pure overhead. P1.3 classifies every tool and records the rung; anything above Rung 2 must justify its corpus in that document.

### Not adopted, and why

- **Go.** The press emits Go. m3llm's tools are Python with native dependencies (curl_cffi, json2docx, faster-whisper CT2). Rewriting 18 tools in Go is out of proportion to the benefit. The conventions transfer; the language does not.
- **The generator itself.** The press prints CLIs for third-party APIs from a spec, a HAR, or browser-sniffed traffic. m3llm's tools are first-party logic, not API wrappers — there is nothing for it to read. *Exception worth a separate spike:* for tools that are thin wrappers over an external source (`career_tunisia` over tunisietravail.net, `scisearch` over its upstream), running the press against that source may produce a better CLI than the current hand-rolled scraper. Out of scope here; log it as a follow-up.
- **The Non-Obvious Insight framing.** The NOI exists to discover what a third-party API is secretly good for when you did not build it. These tools were written for known use cases by the person specifying this migration. Applying it here is ceremony.

### The token argument does not apply to the product

The press claims CLIs cost ~100x fewer tokens than MCP tool definitions. The **mechanism** is real: MCP tool schemas are loaded into context for every attached server, whereas a CLI is discovered on demand via `--help`. The **magnitude is an unverified vendor claim** — no measurement is published.

More important: in this architecture LibreChat agents reach the tools over MCP regardless. Whatever token saving the CLI form yields does not accrue to m3llm.cafe end users. It accrues to shell agents — the opencode/looper dev loop, CI, cron. That is a real benefit and a real reason to do this, but the justification for the CLI must be testability, host-independence and dev-agent reuse, not end-user token cost.

## Requirements

### Phase 1 — Reduce OWUI dependency surface / build the core

- [ ] **P1.1 — Audit & document the real OWUI coupling surface.** Produce `doc/migration/coupling-audit.md` mapping every OWUI touchpoint (5 filters, sync_plugins.py, build_openwebui.sh + 7 sed patches, Rich UI postMessage bridge, model metadata, knowledge ingestion, STT patches, Caddy rules). Key off `M3LLM_REQUIRED_TOOL_IDS` / `_FILTER_IDS` / `_SKILL_IDS` — NOT AGENTS.md (stale: 17 tools / 3 filters; reality is 19 tools / 5 filters).
- [ ] **P1.2 — Extract filter logic kernels from the Pipe shell.** For each of the 5 filters (error_handler, memory_filter, msa_tunisien_filter, tunisian_holiday_filter, vision_router), separate portable logic (regex tables, translation maps, holiday triggers, model-rewrite rules) from the OWUI `Pipe`/`inlet`/`stream`/`outlet`/`__event_emitter__` shell. Output: `plugins/functions/<name>/<name>_kernel.py`, pure Python, zero `open_webui.*` imports.
- [ ] **P1.3 — Classify every tool on the creativity ladder.** `doc/migration/tool-rungs.md`: for each of the 18 portable tools, its rung, and for anything above Rung 2, the corpus that justifies a local store. Explicit "no store" verdicts required for the generators. This document gates P1.6.
- [ ] **P1.4 — Build the shared core package.** Move the 18 portable tools into `m3llm_tools/` as plain callables with typed signatures and no host imports. Verify with `grep -r "open_webui" plugins/tools/ --include="*.py" | grep -v sub_agent` returning nothing.
- [ ] **P1.5 — Build `m3llmctl` with the agent-native conventions.** Typer, one subcommand per tool. All flags listed above, auto-JSON when piped, typed exit codes, actionable errors, bounded output. `m3llmctl <tool> --describe` emits the tool's JSON Schema.
- [ ] **P1.6 — Build the data layer for Rung 3+ tools only.** Domain-specific SQLite tables (real columns, not JSON blobs), FTS5 indexes, incremental `sync` with cursor tracking, `search`, `sql`. Per the rung classification, not by default.
- [ ] **P1.7 — Define the manifest as the single source of truth.** `m3llm_tools/manifest.py` (emitted to `tools/manifest.json`): per tool — name, description, JSON Schema, `output_kind: text|json|ui-html`, required env vars (ex-`Valves`), timeout, rung. Both entrypoints read it; a CI check regenerates it and fails on drift.
- [ ] **P1.8 — Centralize OWUI-native references.** Collect OWUI-native tool names (`search_web`, `add_memory`, `search_memories`, `list_memories`) and OWUI-specific references from `config/SYSTEM_PROMPT.md` and the skill markdowns into `config/owui_native_refs.json`.
- [ ] **P1.10 — Build a tool-selection eval.** A fixture set of prompts with a known-correct tool, run against the main agent with all 18 attached, per model served behind LiteLLM. Records selection accuracy and the confusion pairs. This is the instrument that tells you whether description tightening is working and whether any small model needs a reduced surface.
- [ ] **P1.11 — Rewrite tool descriptions for schema economy.** The current descriptions are OWUI docstrings, written as prompt material and verbose. With all 18 schemas in context on every turn of the main agent, description length is a fixed per-turn cost. Rewrite tight, move shared context into `serverInstructions` instead of repeating it per tool, and drop optional parameters that no caller uses.
- [ ] **P1.12 — Make the AGENTS.md inventory generated.** Correct the tool/filter counts and the `career_tunisia` description, then replace the hand-typed inventory with a block generated from `tools/manifest.json` between `<!-- BEGIN generated:tools -->` / `<!-- END generated:tools -->` markers. Extend the AC-7 drift job to regenerate and diff AGENTS.md alongside the manifest. Add the rung column once P1.3 lands.
- [ ] **P1.9 — Document the build/sed-patch layer being discarded.** The 7 guarded sed patches in `scripts/build_openwebui.sh` (NODE_OPTIONS, WEBUI_NAME rebrand, `<title>`, isSameOrigin postMessage bridge, 3 Whisper vars, beam_size, pyodide removal) and the `openweb-ui/` overlay.

### Phase 2 — Build the LibreChat-side replacements

- [ ] **P2.1 — Produce a porting matrix (`doc/migration/porting-matrix.md`).**
  - 18 tools → `m3llm_tools` core, exposed twice: `m3llmctl` and the `m3llm-mcp` server; `Valves` → `customUserVars` on the MCP server entry, injected as env; docstrings → manifest `description`; HTML-returning tools declare `output_kind: ui-html`.
  - 5 filters → error_handler → typed exit codes + MCP error mapping; msa_tunisien_filter → proxy/middleware shim (no supported per-message hook); tunisian_holiday_filter → skill with `always-apply: true`; vision_router → LiteLLM config (evaporates); memory_filter → LibreChat User Memory + agent instructions.
  - `sub_agent` → LibreChat native subagents; not ported.
  - config/SYSTEM_PROMPT.md → per-agent Instructions.
  - 13 skills → SKILL.md files. Additionally, following the press's CLI+skill pairing, each Rung 3+ tool ships a companion SKILL.md documenting its compound commands — the invocation patterns an agent will not infer from the schema alone.
  - knowledge/ + oikb sync → RAG API bulk ingestion; `knowledge_descriptions.json` → agent instructions.
  - STT → OpenAI-compatible faster-whisper shim via `speech.stt.openai.url`.
  - LiteLLM → custom endpoint in `librechat.yaml`; patched `streaming_handler.py` becomes dead weight.
  - Brand → `client/src/style.css` variables + `client/tailwind.config.cjs`; rebuild-per-change cadence.
  - Auth → Supabase GoTrue via LibreChat OIDC bridge (`OPENID_*`; JWT issuer/audience must match `AUTH_JWT_SECRET`); free/Prestige gating → roles/groups; per-tool gating → resolve per R7 below.
  - **Constraint: all 18 tools are attached to the main `m3llm-general` agent.** Per-agent tool subsetting is therefore not available as a context-cost lever for that agent. It remains available for the specialised agents (pedaGogue et al.), which should carry only what they use.
- [ ] **P2.2 — Build `m3llm-mcp`.** Python `mcp` SDK, `streamable-http`. Reads the manifest, registers one tool per entry, calls the core function in-process, maps the return to `text`, structured content, or an mcp-ui `UIResource` per `output_kind`, and maps typed exceptions to MCP errors using the same code taxonomy as the CLI exit codes.
- [ ] **P2.3 — Build the `m3llm-tools` container image.** Python base + tool dependencies + `m3llmctl` + `m3llm-mcp` + the SQLite volume for Rung 3+ stores. Single deployment unit for the tool layer.
- [ ] **P2.4 — Build a `librechat.yaml` skeleton.** LiteLLM custom endpoint; **two** MCP server entries against the same `m3llm-tools` container — `m3llm-tools-shared` with no user placeholder and no `customUserVars` (app-level persistent connection), and `m3llm-tools-user` carrying only the tools that genuinely need a per-user secret; `mcpSettings.allowedDomains`; `speech.stt.openai.url`; skills dir; endpoints; interface permissions; `OPENID_*` at Supabase. Both entries are attached to `m3llm-general`, so the split changes connection lifecycle, not tool availability.
- [ ] **P2.4b — Audit which `Valves` are actually per-user.** For each of the 18 tools, classify its current `Valves` as global configuration (→ container env, shared server entry) or per-user credential (→ `customUserVars`, user-scoped entry). Default to global; `customUserVars` forces a user-level connection that LibreChat tears down after 15 minutes of inactivity, so every entry in that bucket costs a reconnect on the next cold call.
- [ ] **P2.5 — Adapt Rich UI embeds to the LibreChat MCP-UI iframe system.** LibreChat v0.8.7+ bundles `@mcp-ui/client@^5.7.0` — interactive tool-result iframes with bidirectional postMessage work without a frontend fork or sed patch. Work: (a) tools return HTML; `m3llm-mcp` wraps it as a `UIResource` (`mimeType: 'text/html;profile=mcp-app'`) — the CLI returns the same HTML on stdout for testing; (b) change iframe postMessage payloads from OWUI events to the three mcp-ui action types (`prompt`, `tool`, `intent`); (c) `iframe:height` auto-handled via `ui-size-change`. Verdict: flashcards ✅, chitranj/chess ✅, openui ✅, visuals_core ✅. Gap: career_tunisia DOCX/PDF download needs `allow-downloads` in `sandboxPermissions` (one line in `ToolCallInfo.tsx`).
- [ ] **P2.10 — Emit MCP progress notifications from long-running tools.** For every tool whose median runtime exceeds a few seconds (career_tunisia scraping, docling, scisearch), emit `notifications/progress` from `m3llm-mcp`. This is the successor to OWUI's `__event_emitter__`: it renders live on the tool-call card, and because `MCPManager.callTool` sets `resetTimeoutOnProgress`, it also stops long calls from tripping the tool-call timeout.
- [ ] **P2.11 — Classify tools for background execution.** LibreChat exposes a per-tool `run_in_background` opt-in (`tool_options[toolId].run_in_background`, gated by the `run_in_background` agents capability) with `check_background_task` polling. Mark the slow, non-interactive tools background-eligible so the agent is not blocked on them; keep the Rich UI tools foreground, since their result must land on a tool-call card to render — upstream already excludes artifact-first tools via `EXCLUDED_BACKGROUND_TOOL_NAMES`.
- [ ] **P2.12 — Decide the eager-execution setting for `m3llm-general`.** LibreChat prestarts a tool as soon as its arguments parse out of the model's stream, removing the argument-assembly wait from every call. The guard fails the run when prestarted and final arguments differ, and the model's retry re-triggers it until the recursion limit — a loop specific to tools taking large text arguments. Identify which m3llm tools take long strings (openui specs, visuals_core content, any prompt-carrying parameter). If any do, either name them in `excludeToolNames` or set `eager_execution: false` on the agent and accept the lost prestart. Default (unset) keeps eager on.
- [ ] **P2.13 — Set `MCP_DEFAULT_TIMEOUT_MS` and per-tool timeouts.** Derive from the measured p95 of each tool rather than a global guess; the manifest already carries `timeout_s`.
- [ ] **P2.6 — Prototype the faster-whisper OpenAI-compatible shim.** FastAPI wrapping `models/whisper-small-ar-ct2/`, exposing `/v1/audio/transcriptions`, with `WHISPER_BEAM_SIZE`/`CPU_THREADS`/`NUM_WORKERS` on the shim side.
- [ ] **P2.7 — Prototype the msa_tunisien_filter shim.** Proxy/middleware in front of LibreChat applying MSA→Tunisian translation on every message — the one filter with no LibreChat equivalent and no prior art upstream. Both input and output paths.
- [ ] **P2.8 — Write the new sync/deployment script.** Replace `scripts/sync_plugins.py` (96 KB, 100% OWUI REST): `librechat.yaml` generation, manifest validation, skill dir population, RAG ingestion, agent creation via the LibreChat admin API.
- [ ] **P2.9 — Write `docker-compose.librechat.yml`.** api, client, mongodb, meilisearch, vectordb, rag_api, `m3llm-tools`, faster-whisper shim, alongside caddy, litellm, redis, searxng, docling-serve, stockfish, supabase.

### Phase 3 — Migrate existing data

- [ ] **P3.1 — OWUI→LibreChat chat-history migration script.** Read OWUI chat JSON blobs from the `open-webui-data` SQLite volume, reconstruct the message tree (parent/child ids), write to LibreChat `Conversation`/`Message` MongoDB collections or emit the importer-expected `conversations.json`. Handle schema mapping, timestamps, attachment refs, file relocation. LibreChat's importer supports only ChatGPT/Claude/ChatbotUI v1 — no OWUI path exists.
- [ ] **P3.2 — Users via Supabase OIDC.** Users are not migrated; they keep logging in through Supabase. Verify the bridge creates LibreChat user records on first login. Re-seed the admin account. Map free/Prestige gating to roles/groups.
- [ ] **P3.3 — Memories.** Export `open_webui.models.memories` into LibreChat User Memory. The Al-Tadaruj flow is memory-dependent — verify the pedagogue skill still works.
- [ ] **P3.4 — Knowledge base.** Bulk-ingest `knowledge/` (~50 .md/.txt) into the RAG API (PGVector), replacing `oikb sync`. Re-express `knowledge_descriptions.json` as agent instructions or skill text.
- [ ] **P3.5 — Config.** Re-create agents, the `m3llm-tools` MCP entry, 13 skills, prompts, prompt suggestions.
- [ ] **P3.5b — Update AGENTS.md for the LibreChat architecture.** Rewrite the prose sections: OWUI Pipe/filter model → LibreChat agents + MCP, `sync_plugins.py` → the new deployment script, build/sed-patch pipeline → gone, `m3llmctl` and `m3llm-mcp` as the two tool entrypoints, the CLI contract, and the msa_tunisien proxy shim. The generated inventory block updates itself.
- [ ] **P3.6 — Cutover & decommission.** Switch Caddy routing. Keep OWUI read-only for 30 days as fallback, then decommission the container, the `open-webui-data` volume, and `build_openwebui.sh`.

## Testing Requirements

> **Mandatory**: the dev agent MUST follow the project's TDD workflow.

### Verification harness (adapted from the press)

The press gates on four mechanical checks — scorecard, dogfood, proof-of-behavior, live smoke. Three transfer directly and become CI jobs:

- **Flag proof.** Every flag registered on a `m3llmctl` subcommand is referenced by that subcommand's implementation. Catches dead flags.
- **Pipeline proof.** For every Rung 3+ tool, every SQLite table has both a write path (`sync`) and a read path (`search`/`sql`). Catches ghost tables.
- **Parity proof.** Every manifest entry is reachable from both entrypoints, and `m3llmctl <tool> --describe` matches the schema `m3llm-mcp` registers. Catches drift between the two surfaces.
- **Live smoke (read-only).** Per tool, one real invocation, `--limit 1`, 10s timeout, GET-equivalent only, never mutating. Runs nightly, not on every PR.

### Test Cases Document
- [ ] `doc/migration/test-cases.md`, IDs `TC-MIG-NNN`:
  - TC-MIG-001: `m3llmctl scisearch` returns the same payload as the OWUI tool, asserted with no LLM host in the loop
  - TC-MIG-002: piping `m3llmctl <tool>` yields JSON with no `--json` flag; a TTY yields a table
  - TC-MIG-003: `--compact` output is a strict subset of full output and preserves every high-gravity field
  - TC-MIG-004: each error class returns its typed exit code (2/3/4/5/7) and an error message naming the offending flag
  - TC-MIG-005: a `ui-html` tool returns a valid `UIResource` over MCP and the same HTML on CLI stdout
  - TC-MIG-006: a `customUserVar` reaches the tool and never appears in a process argument list
  - TC-MIG-007: for a Rung 3 tool, `sync` then `search --data-source local` returns results with the network disabled
  - TC-MIG-008: msa_tunisien_filter shim translates MSA→Tunisian on both paths
  - TC-MIG-009: faster-whisper shim transcribes Arabic dialectal audio at the OWUI baseline
  - TC-MIG-010: chat-history migration preserves message tree, timestamps, attachment refs
  - TC-MIG-011: user logs in via Supabase OIDC with the correct role/group

### Unit Tests
- [ ] Convention conformance suite across all 18 tools: flags present, auto-JSON, exit-code taxonomy, error message shape, bounded output hint
- [ ] Per extracted `_kernel.py` filter module — identical output to the OWUI shell version
- [ ] `m3llm-mcp`: schema registration, env injection, `output_kind` → content-block mapping (all three), exception → MCP error mapping
- [ ] Store layer for Rung 3+ tools: incremental sync cursor, FTS5 query, `UpsertX` writes the table `SearchX` reads
- [ ] faster-whisper shim `/v1/audio/transcriptions` contract
- [ ] Chat-history migration on a fixture OWUI SQLite DB
- [ ] Coverage target: >80% on all new migration code

### E2E Tests
- [ ] Stack comes up via `docker-compose.librechat.yml` and serves a chat
- [ ] An agent invokes `scisearch` through `m3llm-mcp` and receives expected data
- [ ] flashcards renders an interactive iframe and its `prompt` action reaches the chat
- [ ] User logs in via Supabase OIDC and sees migrated history with correct tree structure
- [ ] Arabic transcription through the shim
- [ ] msa_tunisien_filter shim end-to-end

## Acceptance Criteria

- [x] **AC-1** — `doc/migration/coupling-audit.md` maps all touchpoints in P1.1 — pre-merge; surface: PR diff
- [ ] **AC-2** — `grep -r "open_webui" plugins/tools/ --include="*.py" | grep -v sub_agent` returns zero — pre-merge; surface: CI grep job
- [ ] **AC-3** — Each of the 5 `_kernel.py` modules has zero `open_webui.*` imports and passing unit tests — pre-merge; surface: CI `unit`
- [x] **AC-4** — `doc/migration/tool-rungs.md` assigns a rung to all 18 tools, with a named corpus for every tool above Rung 2 and an explicit "no store" for every generator — pre-merge; surface: PR diff
- [ ] **AC-5** — All 18 tools pass the convention conformance suite — pre-merge; surface: CI `contract` job
- [ ] **AC-6** — Flag proof, pipeline proof and parity proof all pass — pre-merge; surface: CI `proofs` job
- [ ] **AC-7** — `tools/manifest.json` is byte-identical to the regenerated output (no drift) — pre-merge; surface: CI regeneration diff
- [ ] **AC-8** — `--compact` token reduction measured per tool against full output and recorded in `doc/migration/compact-gains.md`; any tool below 30% reduction either widens its high-gravity field set or drops the claim — pre-merge; surface: committed measurement
- [ ] **AC-9** — `scisearch` via `m3llmctl` returns results identical to the OWUI version on a fixture query, with no LibreChat instance running — pre-merge; surface: CI test
- [ ] **AC-10** — A `ui-html` tool returns a valid `UIResource` and renders interactively in a local LibreChat instance — pre-merge; surface: local repro + E2E
- [ ] **AC-11** — For one Rung 3 tool, `sync` followed by an offline `search` returns results with the network disabled — pre-merge; surface: CI test with network namespace disabled
- [ ] **AC-11b** — Total token cost of the 18 tool schemas as sent to the model is measured before and after P1.11 and recorded in `doc/migration/schema-cost.md` — pre-merge; surface: committed measurement
- [ ] **AC-11c** — Tool-selection eval passes an agreed accuracy floor on every model served to the main agent — pre-merge; surface: CI eval job
- [ ] **AC-12** — `doc/migration/porting-matrix.md` maps every component (19 tools, 5 filters, 13 skills, knowledge base, STT, LiteLLM, brand, auth) — pre-merge; surface: PR diff
- [ ] **AC-13** — `librechat.yaml` validates and `m3llm-tools` is reachable from the api container — pre-merge; surface: `docker compose config` + connectivity smoke test
- [ ] **AC-14** — faster-whisper shim transcribes fixture Arabic audio at ≥95% word-accuracy vs. the OWUI baseline — pre-merge; surface: local repro + unit test
- [ ] **AC-15** — msa_tunisien_filter shim translates a fixture MSA message — pre-merge; surface: local repro + unit test
- [ ] **AC-16** — Chat-history migration on a fixture OWUI SQLite DB produces a correct message tree — pre-merge; surface: unit test
- [ ] **AC-17** — `docker-compose.librechat.yml` comes up locally and serves a chat with tools available — pre-merge; surface: `docker compose up` + smoke test
- [ ] **AC-18** — Supabase OIDC bridge authenticates a test user — pre-merge; surface: local repro
- [ ] **AC-19** — Cutover plan documented with rollback procedure — pre-merge; surface: PR diff
- [ ] **AC-19b** — Every tool with a median runtime above 3 s emits at least one `notifications/progress` before completing, verified against a local LibreChat instance — pre-merge; surface: E2E test
- [ ] **AC-19c** — A run exercising the tools identified in P2.12 completes without the "changed after eager execution started" error across 20 consecutive invocations — pre-merge; surface: CI repeat-run job
- [ ] **AC-20** — AGENTS.md is regenerated by the drift job with no diff, and its prose describes the LibreChat architecture with no surviving reference to OWUI Pipes, `sync_plugins.py`, or `build_openwebui.sh` — pre-merge; surface: CI drift job + grep check on the PR diff
- [ ] **AC-21** — Every phase-closing PR touches AGENTS.md or states in its description why no change was needed — pre-merge; surface: PR template checklist

## Dependencies

- None

## Design Considerations

### OWUI coupling (severity)
- 18/19 tools: LOW (pure Python, zero OWUI imports) — move into the core as-is
- `sub_agent`: CRITICAL (2,870 lines, 30+ OWUI imports) — not ported
- 5 filters: MEDIUM-HIGH (Pipe shell not portable; logic kernels are)
- `sync_plugins.py` (96 KB): CRITICAL (100% OWUI REST) — rewritten, materially smaller under the manifest model
- Build/sed patches: CRITICAL (7 patches) — discarded
- LiteLLM: LOW — portable as-is
- Data model: MEDIUM-HIGH (SQLite → MongoDB; no OWUI chat importer)
- Auth: MEDIUM — commits to full Supabase via OIDC bridge
- STT: LOW-MEDIUM — model artifact portable, needs an OpenAI-compatible shim

### LibreChat architecture
- Node.js + React monorepo; MongoDB + Meilisearch + PGVector + RAG API
- Custom tools reach agents only via `mcpServers` or `actions` (OpenAPI/HTTP). No shell tool, no plugin API.
- Tools attach per-agent, not per-model; no `meta.toolIds` analogue
- No Pipe/filter system — an upstream issue search (filter / middleware / message transformation / pipe function / pre-processing) found no prior art and no open feature request
- No runtime CSS mount — rebuild per branding change (upstream request #5389)
- Skills port ~1:1; subagents native; MIT license

### LibreChat iframe / postMessage bridge
LibreChat v0.8.7+ bundles `@mcp-ui/client@^5.7.0`. Renderers: `MCPUIResource.tsx`, `UIResourceCarousel.tsx`, `ToolCallInfo.tsx` (tool-call results — the chess/flashcard case). iframes use `srcDoc` + `sandbox="allow-scripts"`. HTML must arrive as a `UIResource` (`mimeType: 'text/html;profile=mcp-app'`), which `m3llm-mcp` produces. `@mcp-ui/client` checks `event.source === iframe.contentWindow` rather than `event.origin`, so the OWUI opaque-origin problem and its sed patch disappear. Action types: `prompt`, `tool`, `intent`; `iframe:height` auto-handled via `ui-size-change`. `handleUIAction` in `client/src/utils/index.ts` maps actions to `ask({text})` and auto-submits. Sandbox mutable via `htmlProps.sandboxPermissions` — `allow-downloads` needed for career_tunisia. The Artifacts feature (Sandpack) is a separate path, not a substitute. MCP Apps PR #11799 is unmerged; treat as a future upgrade path.

### Printing Press — what was taken and what was left
Source: `printingpress.dev` and `mvanhorn/cli-printing-press` (MIT), which credits Peter Steinberger's `discrawl` / `gogcli` and Trevin Chow's agent-native CLI principles.

Taken: the dual-entrypoint shape (one core, CLI + MCP, zero duplication); the agent-native flag set, auto-JSON-when-piped, `--compact`, typed exit codes, actionable errors, bounded output; the creativity ladder as a classification tool; the flag/pipeline proofs as CI gates; CLI-plus-companion-skill pairing.

Left: Go as the implementation language; the generator itself (it reads specs, HARs or sniffed traffic from third-party APIs — m3llm's tools are first-party logic with nothing to read); the Non-Obvious Insight framing (a discovery device for APIs you did not build).

Open follow-up, out of scope here: for the tools that are thin wrappers over an external source — `career_tunisia` over tunisietravail.net, `scisearch` over its upstream — running the press against that source could produce a better CLI than the current hand-rolled scraper. Worth a timeboxed spike after cutover, not during the migration.

### Upstream performance work relevant to the tool layer

Surveyed via the GitHub API on `danny-avila/LibreChat`; the survey hit the API rate limit partway and is not exhaustive.

Directly usable:
- **Eager tool execution** — prestarts a tool from partially-streamed arguments. On by default. #14371 documents the large-argument failure loop; #14372 adds the per-agent `eager_execution` toggle and shows the built-in `excludeToolNames` set (`create_file`, `edit_file`, `execute_code`, `bash_tool`, `ask_user_question`) does *not* cover custom or MCP tools.
- **Background tool calls** — #14197, extended by #14386 (Code Interpreter) and #14407 (actions and plugin tools); per-tool `run_in_background` opt-in with `check_background_task` polling.
- **MCP progress notifications** — #14240 (model-facing, for backgrounded calls) and #14241 (live on the tool-call card). No manager plumbing needed; the SDK attaches a `progressToken` whenever `onprogress` is passed in request options.
- **Configurable tool-call timeout** — #13774, `MCP_DEFAULT_TIMEOUT_MS`.

Not our bottleneck, recorded so it is not mistaken for one: #14016 (cache MCP server access calculation), #14019 (defer feature-catalog loading at startup), #14020 / #14075 (cache resolved ACL principals), #14077 (skip redundant permission queries on the MCP servers list). These target `/api/mcp/servers` and startup ACL work in deployments with hundreds of accessible agents per user — #14016 is filed against ~50 DB-backed servers and 400+ agents. m3llm has a handful of agents. Revisit only if agent count grows an order of magnitude.

Connection-stability bugs to track, since the user-scoped server entry depends on reconnect behaviour: #14608 (orphaned MCP reconnection loops reopening sessions), #14351 (optional SSE GET failures tearing down the POST channel).

Adjacent and open: #13540 (Live Artifacts — sandboxed HTML that calls MCP tools), #13831 (MCP Apps support).

### Key risks
- **R1** — Tool porting is 18 core modules + 2 entrypoints + 1 manifest. Lower effort than an N-server MCP rewrite. The manifest becomes the drift surface; mitigated by AC-7 and the parity proof.
- **R2** — No Pipe/filter system → msa_tunisien_filter needs a proxy shim, no prior art
- **R3** — No runtime CSS mount → rebuild-per-change branding cadence
- **R4** — No OWUI chat importer → custom migration script
- **R5** — ~~Rich UI postMessage bridge may need a frontend fork~~ RESOLVED: native `@mcp-ui/client` support
- **R6** (new) — Scope creep up the ladder. Rungs 3–5 are the press's most attractive material and the least necessary here: `sync`/`search`/`health`/`bottleneck` on tools with no corpus is invented work inside a migration that already spans 4–8 weeks. P1.3 is the gate; anything above Rung 2 without a named corpus in that document does not get built.
- **R7** (sharpened) — With all 18 tools on a single agent shared by all tiers, free/Prestige gating has nowhere platform-native to live. Three options, none free: (a) gate inside the tool layer using the `{{LIBRECHAT_USER_ROLE}}` placeholder — but any user placeholder forces a user-level connection with the 15-minute teardown, reimposing the reconnect cost on every gated tool; (b) split `m3llm-general` into a free and a Prestige variant, which contradicts the single-main-agent constraint; (c) confirm the gating is model-level rather than tool-level and let LiteLLM enforce it, leaving all tools open. Establish which of these the current OWUI behaviour actually is before P2.4 — the original spec describes both group gating and model-level tool gating, and they are not the same requirement.
- **R8** (new) — Tool-selection accuracy with 18 tools attached to one agent. The mechanism (more near-neighbour tool descriptions → more misrouting) is well attested in practice; I have no citable threshold, and it will differ across the models served behind LiteLLM. Treat as measurable, not assumed: P1.10 builds the eval.

### AGENTS.md — stale today, generated tomorrow
AGENTS.md currently documents 17 tools / 3 filters / "CV uploaded to Supabase Storage". Reality: 19 tools, 5 filters, `career_tunisia.py` scrapes `tunisietravail.net` via curl_cffi + json2docx locally. Phase 1 keys off `M3LLM_REQUIRED_*` rather than AGENTS.md until the two converge.

It went stale because it was hand-maintained against a moving codebase, so re-typing the correct numbers once would only reset the clock. `tools/manifest.json` is already the generated single source of truth guarded by a no-drift CI check (AC-7); the tool and filter inventory sections of AGENTS.md are generated from it between marker comments, and the same CI job fails when they diverge. Prose sections stay hand-written.

AGENTS.md is also the operating guide the opencode/looper dev agents read while executing this migration. A stale copy does not merely misinform a future reader, it misdirects the agents doing the work, and the architecture moves under them at each phase boundary. Updating it is on the critical path, not an appendix.

## Out of Scope

- Porting the `sub_agent` tool
- Rewriting any tool in Go
- Running the Printing Press generator against the external sources behind `career_tunisia` / `scisearch` (post-cutover spike)
- Rung 4–5 insight commands (`health`, `bottleneck`, `trends`) for any tool
- Decommissioning the OWUI container before the 30-day fallback window
- Migrating Supabase Edge Functions / Storage
- Post-cutover production telemetry / real-user soak validation
