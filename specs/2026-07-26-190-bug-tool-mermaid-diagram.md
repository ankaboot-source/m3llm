# visuals_core `render_flowchart` — emit Mermaid instead of ASCII (bug #190)

> **Issue:** [ankaboot-source/m3llm#190](https://github.com/ankaboot-source/m3llm/issues/190) — `bug(tool): mermaid diagram not working`
> **Date:** 2026-07-26
> **Status:** Planning spec — fix `render_flowchart` so it produces a real, rendered Mermaid flowchart instead of an ASCII-art `<pre>` card.
> **Base branch:** `main`
> **Reference conversation:** https://m3llm.cafe/c/38895883-7829-4b8a-aaba-782908973721
> **Supersedes:** `specs/2026-07-25-190-bug-tool-mermaid-diagram.md` (same plan, re-verified against `main` on 2026-07-26; line numbers and claims below confirmed by reading the actual source).

---

## Problem

A user asked m3llm to render a multi-step process ("Processus Drone FPV Solaire") as a flowchart. The model correctly called `visuals_core.render_flowchart` with a valid `steps` array (18 edges, each `{from, to, label}`) and `mode: "embed"`. The tool returned `{"status":"success","code":"ui_component",...}` and the embed iframe rendered — **but the rendered content is ASCII art**, not a Mermaid diagram:

```
[💡 IDÉE : Drone FPV Solaire] --Frame + Moteurs + FC + Panneaux PV--> [📋 CHOISIR COMPOSANTS + SOLAIRE]
[📋 CHOISIR COMPOSANTS + SOLAIRE] --Watts moteurs + VTX + FC = besoin mini--> [🧮 CALCUL PUISSANCE NÉCESSAIRE]
...
```

The user expected a **real flowchart diagram** (boxes + arrows laid out graphically). The issue title — "mermaid diagram not working" — confirms the expectation: `render_flowchart` should produce a Mermaid diagram, the same way the `engineer.generate_schematic` tool already does.

### Root cause

`plugins/tools/visuals_core/visuals_core.py:1048-1119` (`render_flowchart`) builds a **textual** representation and wraps it in `_as_html_pre_card` (defined at `visuals_core.py:989`), which puts the ASCII string inside an HTML `<pre>` element. There is no Mermaid code generation and no Mermaid CDN script. The `direction` parameter (`lr`/`tb`) only switches between two ASCII layouts — it never produces `flowchart LR` / `flowchart TB` Mermaid syntax.

In contrast, `plugins/tools/engineer/engineer.py:728-783` (`generate_schematic`) already implements the correct pattern: it wraps Mermaid source in an HTML page with the Mermaid CDN (`https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js`), escapes `</` to prevent script-breakout (`engineer.py:763`), and falls back to a fenced ```mermaid markdown block when the CDN is disabled (`engineer.py:759`). `render_flowchart` should do the same.

### Why the model picked `render_flowchart` (and why that's correct)

The system prompt lists `visuals_core` in the flat tool index, and the tool's docstring advertises `render_flowchart` as the method for flowcharts. The model routed correctly — the tool itself is broken. Per the context-economy rule, the fix belongs in the tool, not the prompt.

### Scope confirmation

- **In scope:** `render_flowchart` in `visuals_core` — make it emit Mermaid `flowchart` syntax and render via the Mermaid CDN, with a fenced-markdown fallback when the CDN is off.
- **Out of scope:** `render_timeline`, `render_tree`, chart/heatmap/table methods (they have distinct output contracts; only `render_flowchart` is named in the bug). The `engineer.generate_schematic` tool is the reference pattern — it is **not** modified. System prompt and skill markdown are untouched (context-economy rule: the docstring is the primary surface for tool behavior).

---

## Goals

1. **`render_flowchart` produces a real Mermaid flowchart** in embed mode: a graphically laid-out diagram with nodes and labeled edges, rendered by the Mermaid CDN inside the sandboxed iframe — not ASCII art in a `<pre>`.
2. **Graceful fallback** when `allow_external_cdn` is `False` or FastAPI/`HTMLResponse` is unavailable: return a fenced ```mermaid markdown code block (OpenWebUI renders fenced Mermaid natively), so the user still gets a diagram, not ASCII.
3. **No regression** for the `direction` parameter: `lr` → `flowchart LR`, `tb` → `flowchart TB`.
4. **Safe HTML**: escape `</` in node/label text to prevent breaking out of the Mermaid div / the page (same hardening as `engineer.generate_schematic`).
5. **Regression test** added to `plugins/tools/visuals_core/test_unit.py` (which does not exist yet — confirmed: the directory contains only `visuals_core.py`) covering: Mermaid syntax generation, `direction` mapping, `</` escaping, text-mode fallback, and the empty/invalid-input error paths.
6. **No new files outside the plugin's own directory** (per AGENTS.md "No new files unless explicitly requested" — the test file is part of the plugin checklist and is allowed).

**Non-goals:** adding Mermaid rendering to `render_timeline`/`render_tree`; changing the `engineer` tool; touching the system prompt; adding new valves beyond reusing the existing `allow_external_cdn` (valve at `visuals_core.py:101`, default `True`).

---

## Approach

Reuse the **proven Mermaid embed pattern** from `engineer.generate_schematic` (`engineer.py:761-779`). The change is localized to `render_flowchart` and one new private helper.

### Step 1 — Generate Mermaid `flowchart` source from the edges

Replace the ASCII builder (`visuals_core.py:1079-1110`) with a Mermaid-source builder:

- Map `direction` to the Mermaid graph direction: `"lr"` → `flowchart LR`, `"tb"` → `flowchart TB` (default `tb`).
- Assign stable node IDs (`N0`, `N1`, …) in first-seen order so labels with spaces/emojis/special chars don't break Mermaid syntax. Keep a `name → id` map.
- Emit `flowchart <DIR>` as the first line.
- Emit one `  N0["<escaped from>"]` node-definition line per unique node (declaring all up front is safest and idempotent).
- Emit one `  N0 -- "<escaped label>" --> N1` edge line per edge (omit the `-- "..."` if the label is empty → `  N0 --> N1`).
- Escape node text and labels for Mermaid: replace `"` with `&quot;`, and escape `</` → `<\/` (script-breakout hardening, matching `engineer.py:763`).

The resulting `mermaid_code` string is what both the embed and text paths consume.

### Step 2 — Render embed mode via Mermaid CDN (reuse the `engineer` pattern)

In embed mode (when `_resolve_mode(mode) == "embed"` and `HTMLResponse is not None`), build an HTML page identical in structure to `engineer.generate_schematic`'s embed (`engineer.py:764-779`):

```html
<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body { margin:0; padding:16px; background:#fff; font-family:system-ui,sans-serif; color:#222; }
  .caption { font-size:13px; color:#666; margin-bottom:8px; }
  .mermaid { background:#fff; }
</style></head>
<body>
  <div class="caption">{title}</div>
  <div class="mermaid">{safe_mermaid_code}</div>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <script>
    mermaid.initialize({ startOnLoad: true, theme: 'neutral', securityLevel: 'strict' });
  </script>
</body></html>
```

Notes:
- `securityLevel: 'strict'` (matches `engineer.py:777`) — disables click links and forbids HTML in labels, which is the safe default for user-supplied node text.
- `theme: 'neutral'` (matches `engineer`) — renders cleanly on the white iframe background.
- The page background is white (`#fff`), **not** the dark `_BG` palette used by `_wrap_html`. Mermaid's `neutral` theme is designed for light backgrounds; the existing dark `_as_html_pre_card` would make the diagram unreadable. This is a deliberate, scoped departure from the rest of `visuals_core`'s dark palette, justified by Mermaid's theme contract and consistent with the already-validated `engineer` embed.

### Step 3 — Text fallback returns a fenced Mermaid block (not ASCII)

When `_resolve_mode(mode) == "text"` or `HTMLResponse is None`, return:

```
**{title}**

```mermaid
{mermaid_code}
```
```

OpenWebUI renders fenced ```mermaid blocks natively, so even the text fallback produces a real diagram in the chat — not ASCII. This matches `engineer.generate_schematic`'s text path (`engineer.py:759`).

### Step 4 — Keep the existing input validation unchanged

The `_coerce_json(steps, "list")` guard (`visuals_core.py:1061`), the per-step dict check, the `from`/`to` emptiness skip, the `max_rows` cap (valve default 250, `visuals_core.py:105`), and the "No valid edges found" error message all stay. Only the **rendering** of the validated `edges` list changes.

### Step 5 — Add `plugins/tools/visuals_core/test_unit.py` (new file, plugin-scoped)

The plugin currently has **no tests** (confirmed: `plugins/tools/visuals_core/` contains only `visuals_core.py`). Per the AGENTS.md "Adding a new tool — checklist" step 4, every plugin ships `test_unit.py`. This fix adds the missing file with a `TestRenderFlowchart` class covering:

| Test | Asserts |
|---|---|
| `test_basic_tb_flowchart` | 2-edge input → text mode returns str containing `flowchart TB` and `-->` |
| `test_lr_direction` | `direction="lr"` → text contains `flowchart LR` |
| `test_labels_quoted` | edge with a label → label appears inside `-- "..."` |
| `test_empty_label_edge` | edge with empty label → `N0 --> N1` (no `-- "..."`) |
| `test_escapes_script_close` | node text containing `</script>` → embed body has `<\/` and no verbatim `</script>` inside the mermaid div |
| `test_embed_returns_htmlresponse` | embed mode + fastapi present → returns object with `.body`, body contains `cdn.jsdelivr.net` and `mermaid` |
| `test_text_fallback_when_cdn_disabled` | `allow_external_cdn=False` + `mode="auto"` → str with ```mermaid fence |
| `test_invalid_steps_returns_error` | non-list input → returns the "Invalid 'steps'" error string |
| `test_no_valid_edges` | list of dicts missing `from`/`to` → returns "No valid edges found" |
| `test_max_rows_cap` | 300 edges → Mermaid source has ≤ 250 edges (the `max_rows` valve default) |

The fixture pattern follows `plugins/tools/engineer/test_unit.py` (one `Tools()` instance per test class, `@pytest.mark.asyncio` on each async test, `pytest.skip` when `HTMLResponse is None` for embed-only assertions).

### File structure

| File | Action | Responsibility |
|---|---|---|
| `plugins/tools/visuals_core/visuals_core.py` | Modify `render_flowchart` (lines ~1048-1119) + add one private helper `_mermaid_flowchart(edges, direction)` | Generate Mermaid source from edges; render via CDN or fenced markdown |
| `plugins/tools/visuals_core/test_unit.py` | Create | Regression tests for the new behavior (and the validation paths that stay) |

No other files change. The `engineer` tool is the reference, not a dependency.

---

## Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| **Mermaid CDN blocked by the sandbox** — the iframe `sandbox` attribute may not allow external scripts. | Low | The `engineer.generate_schematic` tool already uses this exact CDN + sandbox combo and is user-validated. Reusing the validated pattern inherits the validated sandbox behavior. |
| **Node labels with emojis / special chars break Mermaid parsing.** | Medium | Stable numeric IDs (`N0..Nn`) decouple syntax from label content; labels are quoted (`"..."`) and `"`-escaped. Emojis are valid inside Mermaid quoted strings. `securityLevel: 'strict'` forbids HTML in labels but allows text + emoji. |
| **Dark-mode users see a white iframe.** | Low | The `engineer` embed already ships a white background and is accepted. Mermaid's `neutral` theme is light-only. Matching `engineer` keeps the UX consistent across the two Mermaid-rendering tools. |
| **`render_tree` / `render_timeline` users expect the same upgrade.** | Low | Out of scope for #190. If requested later, the same `_mermaid_*` helper pattern can be extended; the spec does not preclude it. |
| **Regression: callers depending on the ASCII output shape.** | Low | The only caller is the LLM via the tool-call interface; there is no internal Python importer of `render_flowchart` (confirmed by grep — no other plugin imports `visuals_core`). The return type (`Union[str, HTMLResponse]`) and the validation/error strings are unchanged. |
| **`test_unit.py` for `visuals_core` didn't exist — adding it may surface pre-existing bugs in other methods.** | Low | The new file tests **only** `render_flowchart`. Other methods stay untested (status quo) so the PR stays focused on #190. |
| **Mermaid `strict` security level drops labels containing `<...>`.** | Low | Labels are user-supplied free text; `strict` mode treats `<...>` as text, not HTML, so it renders verbatim. Only true HTML injection is blocked, which is the desired behavior. |

---

## Validation

### Unit tests (mandatory, runs in CI)

```bash
pytest plugins/tools/visuals_core/test_unit.py -v
```

Expected: all 10 tests in `TestRenderFlowchart` pass. Embed-mode tests skip cleanly when `fastapi` is not importable in the test env (matching `engineer/test_unit.py`).

### Focused regression check

```bash
# Confirm no other plugin imports render_flowchart (scope isolation):
grep -rn "render_flowchart" plugins/ | grep -v "visuals_core/visuals_core.py"
# Expected: no output (only the definition site matches).

# Confirm the engineer Mermaid pattern is untouched:
grep -n "mermaid.min.js" plugins/tools/engineer/engineer.py
# Expected: 1 match (unchanged reference).
```

### Functional E2E test (browser, mandatory after deploy)

Per AGENTS.md "Functional E2E Test (browser)". This change touches `plugins/**`, so it triggers `sync_plugins.yml` (~5 min). Wait for the green workflow + 2-3 min for the detached sync, confirm the deployed sha matches `git rev-parse HEAD`, then:

1. Open `https://m3llm.cafe/` (home view, `#chat-input`).
2. Send a query that forces `render_flowchart`: *"Dessine-moi le flowchart de montage d'un drone FPV solaire en 5 étapes"* (or reuse the exact 18-step drone payload from the issue).
3. Wait for `Exploring visuals_core` → `browser_wait` 15s → `browser_snapshot`.
4. **Verify**:
   - No `Error: Tool "visuals_core" not found.` (sync succeeded).
   - The `View Result from render_flowchart` block renders an iframe showing a **graphical flowchart** (boxes + arrows), not a `<pre>` with `[A] --> [B]` text.
   - `browser_screenshot` shows the diagram (regression evidence).
5. **Edge case (2nd use case):** send a 1-step flowchart (`[{from:"A", to:"B"}]`) and confirm it still renders a minimal 2-node diagram (no crash on small input).
6. **Fallback case (3rd use case):** temporarily setting `allow_external_cdn=False` is not possible in prod; instead verify in the unit test that the text fallback emits a fenced ```mermaid block. In the browser, confirm the embed path is the one exercised (CDN valve defaults to `True`).

Do **not** mark the bug fixed until at least the happy-path use case (step 2-4) passes end-to-end in the browser.

### Acceptance criteria

- [ ] `render_flowchart` in embed mode returns an `HTMLResponse` whose body contains a Mermaid CDN script and a `<div class="mermaid">flowchart ...</div>`.
- [ ] `render_flowchart` in text mode (or when CDN disabled) returns a string containing a fenced ```mermaid code block.
- [ ] `direction="lr"` produces `flowchart LR`; `direction="tb"` (default) produces `flowchart TB`.
- [ ] Node text containing `</script>` is escaped (`<\/`) in the embed body and does not break out of the mermaid div.
- [ ] `plugins/tools/visuals_core/test_unit.py` exists and `pytest plugins/tools/visuals_core/test_unit.py -v` passes (or skips embed tests when fastapi is absent).
- [ ] No other plugin file is modified; `engineer/engineer.py` is byte-identical to `main`.
- [ ] Browser E2E on https://m3llm.cafe shows a rendered Mermaid flowchart (not ASCII) for the drone payload from the issue.

---

## Implementation notes (for the executing agent)

- **Reference implementation:** `plugins/tools/engineer/engineer.py:728-783` (`generate_schematic`). Copy its HTML page structure, CDN URL, `securityLevel: 'strict'`, and `</`-escaping verbatim — only the Mermaid source generation differs (flowchart vs. free-form code).
- **Do not** use `_as_html_pre_card` or `_wrap_html` for the embed path — their dark palette breaks Mermaid's `neutral` theme. Build the HTML string inline (as `engineer` does).
- **Do not** add a new valve; reuse `allow_external_cdn` (already `True` by default, `visuals_core.py:101`) via the existing `_resolve_mode` (`visuals_core.py:164`).
- **Keep** the existing `edges` validation and `max_rows` cap; only the rendering of `edges` changes.
- **Commit message style:** match recent commits — `fix(visuals_core): render_flowchart emits Mermaid instead of ASCII (#190)` (see `git log --oneline -10` for the `fix(scope): ...` convention).
- **TDD:** write `test_unit.py` first (red), then implement the Mermaid builder + embed (green), then refactor. One commit per step.