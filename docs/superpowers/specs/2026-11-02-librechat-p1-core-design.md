# LibreChat migration — Phase 1 core increment: design & decisions

**Date:** 2026-11-02
**Author:** orchestrator harness session (user absent; opted out of questions — every choice below is mine, recorded for review)
**Spec (source of truth):** GitHub issue #244 — snapshot at `docs/superpowers/specs/2026-11-02-issue-244-librechat-migration-snapshot.md`
**Branch:** `issue-244-p1-core` (stacked on `issue-244` = PR #246)
**Plan:** `docs/superpowers/plans/2026-11-02-librechat-p1-core.md`

## Intent and why

m3llm.cafe runs on a rebranded OpenWebUI deployment. OWUI ≥ v0.6.6 carries a
branding-protection clause that a public rebranded deployment violates past 50
users/30 days. Issue #244 (labels `autonomous`, `approved`) is the accepted
plan: migrate to LibreChat (MIT) in 3 phases, rebuilding the tool layer as an
**agent-native dual entrypoint** — one shared Python core (`m3llm_tools/`),
a Typer CLI (`m3llmctl`) for shell agents/CI, and an MCP server (`m3llm-mcp`)
for LibreChat — per the CLI Printing Press doctrine.

PR #246 already landed the P1 documentation foundation (coupling audit, tool
rungs, OWUI-native refs registry). **This increment delivers the Phase 1 code
core.**

## Scope of this increment

### In

| Issue task | Deliverable |
|---|---|
| P1.2 (AC-3) | 5 filter kernels `plugins/functions/<name>/<name>_kernel.py` + shells delegating + unit tests |
| P1.4 (AC-2) | `m3llm_tools/` shared core: manifest, typed exceptions, registry, output rendering, adapters for all 18 portable tools; zero `open_webui` imports in core; AC-2 grep fixes in `plugins/tools/` (4 tools per coupling-audit §9) |
| P1.5 (AC-5) | `m3llmctl` CLI: full agent-native conventions (flags, auto-JSON when piped, typed exit codes 0/2/3/4/5/7, actionable errors, bounded output, `--describe`) + convention conformance suite |
| P1.6 (AC-11) | Rung-3 store framework (`store.py`, SQLite+FTS5, incremental sync cursors) + **career_tunisia** as the complete exemplar (sync/search/sql, offline test) |
| P1.7 (AC-7) | `m3llm_tools/manifest.py` as single source of truth, emitted to `tools/manifest.json`, deterministic (byte-identical regeneration) + CI drift gate |
| P2.2 (pulled forward — see D6) | `m3llm-mcp` streamable-http server: manifest-driven registration, `output_kind` → text/structured/`UIResource` mapping, typed error mapping |
| AC-6 | Verification harness: flag proof, pipeline proof, parity proof (pytest + CI) |
| P2.1 (AC-12) | `doc/migration/porting-matrix.md` |
| P2.4/P2.9/P2.3 skeletons | `librechat/librechat.yaml`, `librechat/docker-compose.librechat.yml`, `librechat/Dockerfile.m3llm-tools` — clearly marked unvalidated skeletons |
| Docs | `doc/migration/test-cases.md` (TC-MIG-NNN, Given/When/Then), `doc/migration/owui-inventory.md` (salvaged P1.12 inventory), `doc/migration/decisions-p1-core.md`, `.github/workflows/migration.yml` (first pytest gate in this repo) |
| Git substrate | merge `main` into `issue-244` (done, f6b085a) so PR #246 becomes mergeable |

### Out (documented follow-ups, in issue order)

- P1.6 stores for tunisian_ads / tunisian_devoirs / tunisian_news (framework + exemplar prove the pattern; each remaining store needs live-scraper integration time)
- P1.10 tool-selection eval, P1.11 description rewrite + AC-11b schema-cost measurement (need running LiteLLM + models; cannot validate offline)
- P1.12 generated AGENTS.md block (AGENTS.md on `main` is now the Boucle engine guide — the inventory's home moved; see D2/D9)
- P2.3 image build/validation, P2.5 Rich-UI adaptation beyond `UIResource` emission, P2.6 whisper shim, P2.7 msa proxy shim, P2.8 deployment script, P2.10–P2.13 (progress notifications, background classification, eager execution, timeouts)
- All of Phase 3 (data migration, cutover)

## Approaches considered

1. **Move tool code into `m3llm_tools/` now** (literal reading of P1.4). Rejected: OWUI production runs until Phase 3 cutover and `sync_plugins.py` deploys from `plugins/tools/`; moving files breaks the live product mid-migration.
2. **Wrap-in-place: core imports tool logic from `plugins/tools/`** — chosen. Adapters are thin; the physical move happens at cutover when the OWUI host dies. Satisfies the doctrine's actual requirement (one core, two entrypoints, zero host imports in the core).
3. **Skip `m3llm-mcp`, CLI-only first.** Rejected: AC-6's parity proof (a Phase-1 pre-merge gate) requires both entrypoints to exist and agree; the dual surface is the heart of the revised issue.
4. **One PR onto `issue-244`** (append to PR #246). Rejected: #246 passed review as docs-only; burying an implementation in it invalidates the review record. Stacked branch + stacked PR instead.

## Decisions log (mine — user was absent)

- **D1 — Branch strategy.** Work on `issue-244-p1-core`, cut from `issue-244` after merging `main` into it (merge commit f6b085a, pushed; PR #246 unblocked, mergeable by human as the autonomous reviewer requested). PR for this increment: head `issue-244-p1-core`, **base `issue-244`** (clean stacked diff); retarget to `main` once #246 merges. No auto-close keywords anywhere (issue #244 stays open until all 21 ACs land). No labels touched, no assignees, no boucle dispatch triggers (issue #244 carries no `boucle:*` labels; the boucle workflow is label-gated — verified in `boucle.yml`).
- **D2 — AGENTS.md merge conflict.** `main` replaced AGENTS.md with the Boucle engine guide; the branch's P1.12 inventory correction targeted the old project guide. Resolution: AGENTS.md takes `main`'s version verbatim; the corrected 19-tool/5-filter inventory is salvaged to `doc/migration/owui-inventory.md`; the machine-readable inventory becomes `tools/manifest.json` (P1.7) — which supersedes the hand-typed table anyway. Observation (not mine to fix today): the Boucle install appears to have overwritten the project's operating guide wholesale; the pre-Boucle content lives in git history if the project wants it restored somewhere.
- **D3 — Python environment.** System python is 3.14.7; no uv, no pytest/typer/mcp installed. Bootstrap an isolated venv at `m3llm_tools/.venv` (`python3 -m venv`, pip-install `-e ".[dev,tools]"`; `.venv/` already gitignored). If any pinned dep lacks cp314 wheels (watch: `curl_cffi`, `mcp`), fall back to a 3.12 interpreter for the venv **only** and record it here; CI then pins the same version. Repo `.python-version` (3.14) stays untouched.
- **D4 — Manifest unit = tool method, not tool.** OWUI exposes each public method of a Tools class as a separate callable tool. The manifest therefore has one entry per callable method (`id = "<tool>"` if single-method, else `"<tool>.<method>"`), and `m3llmctl` gets one Typer subcommand per tool with methods as sub-subcommands (single-method tools collapse to the tool level). `m3llmctl <tool> --describe` emits the JSON Schema(s). This preserves the issue's "one subcommand per tool" while matching runtime reality.
- **D5 — Adapters, not copies.** Each adapter module `m3llm_tools/adapters/<tool>.py` imports the plugin class from `plugins/tools/<tool>/`, instantiates it, injects Valves from environment (naming: `M3LLM_<TOOL>_<VALVE>` with the legacy name as fallback alias), invokes the method, and normalizes the return into a `ToolResult` (text | json | ui-html). Zero `open_webui` imports inside `m3llm_tools/`. The 4 tools that still import `open_webui` (coupling-audit §9) get lazy/optional-import shims **in place** so AC-2's grep passes without changing OWUI runtime behavior.
- **D6 — `m3llm-mcp` pulled into this increment** (nominally P2.2): required by AC-6 parity proof, which the issue lists as a pre-merge Phase-1 gate. Minimal but real: streamable-http, manifest-driven, `output_kind` mapping incl. mcp-ui `UIResource` (`text/html;profile=mcp-app`), typed exceptions → MCP errors carrying the exit-code taxonomy. Progress notifications (P2.10) deferred.
- **D7 — Store scope.** Framework + career_tunisia exemplar only (see Out). Store commands (`sync`, `search`, `sql`) surface on the CLI generically for any tool with a registered store; sync is pluggable (live scraper vs fixture provider) so AC-11's offline test needs no network. FTS5 schema exactly as `doc/migration/tool-rungs.md` §3.1.
- **D8 — Tests & CI.** Follow repo conventions: `asyncio_mode=auto`, `unit`/`integration` markers, plain asserts, per-package pyproject. New tests live under `m3llm_tools/tests/` (core/CLI/MCP/proofs) and beside each kernel in `plugins/functions/`. Unit tests must not touch the network (existing "unit" tests that do are out of scope to fix). New workflow `.github/workflows/migration.yml` = first pytest gate in this repo: jobs `ac2-grep`, `unit`, `contract` (AC-5), `proofs` (AC-6), `manifest-drift` (AC-7); triggers: PR + push main on relevant paths.
- **D9 — Doc homes.** Issue-pinned paths win: `doc/migration/test-cases.md`, `doc/migration/porting-matrix.md`, `tools/manifest.json`. Decision log: `doc/migration/decisions-p1-core.md` (this file's D-log is copied there at the end so it travels with the migration docs, which are git-whitelisted). Superpowers specs/plans stay under `docs/superpowers/`.
- **D10 — Commit discipline.** Parallel lanes never run git; the orchestrator commits per completed lane (conventional commits, `[skip ci]` where CI is irrelevant), reconciles, then runs the full suite once. Push + PR at the end. Nothing is force-pushed.
- **D11 — Subagent models.** The host's configured explorer/fixer default model is broken (`opencode/mimo-v2.6-flash-free` variant error). All subagents are dispatched with an explicit `model: bailian-cli/qwen3.8-max` override (the session's own provider). Config fix deliberately NOT attempted mid-task.
- **D12 — Python 3.14 validated.** Bootstrap venv (repo root `.venv/`, `python3 -m venv` + pip — manjaro-skill uv preference deviated: uv not installed, sudo/GUI unavailable with user absent) installs ALL core+tools deps on 3.14.7 including `mcp` 2.3.0, `curl_cffi`, `pdfitdown`, `scimesh`, `mcp-ui-server`. CI pins `3.14`. No 3.12 fallback needed.
- **D13 — `aladhan` unavailable on PyPI** under the names referenced (`aladhan`, `aladhanpy`, `aladhan-python-api`). The holiday filter's import is already optional (try/except); the kernel keeps the maghrib check injectable (`maghrib_checker` param), so nothing breaks. Production OWUI image unaffected (its own env).

## Constraints (from issue #244, verbatim intent)

- Typed exit codes: 0 success, 2 usage, 3 not found, 4 auth, 5 upstream API, 7 rate limited.
- Flags on every command: `--json`, `--select`, `--compact`, `--csv`, `--quiet`, `--dry-run`, `--stdin`, `--no-input`, `--yes`, `--no-cache`, `--no-color`; auto-JSON when stdout is not a TTY.
- `sub_agent` is never ported. No Go. No Printing Press generator runs. Rungs 4–5 insight commands not built. `knowledge/` is not mirrored into SQLite (RAG/PGVector owns it).
- TDD mandatory; coverage target >80% on new migration code.
- Manifest regeneration must be byte-identical (deterministic; no timestamps in the JSON).
