# engineer tool — 2D dimensioned drawing generation (ezdxf): impasse & v1 scope

> **Issue:** [ankaboot-source/m3llm#146](https://github.com/ankaboot-source/m3llm/issues/146)
> **Date:** 2026-07-24
> **Status:** Decision spec — recommends deferring Output B (2D dimensioned drawings) to v2 and shipping `engineer` v1 with patent search + Mermaid schematics + patent-drawing retrieval.
> **Base branch:** `main`

---

## Problem

The m3llm OpenWebUI model needs an **`engineer` tool** that lets users explore open patent databases and generate visual schemas of machines so they can understand and build them. Two output modes were validated during design:

- **Output A — Mermaid sequence diagrams**: ✅ works, user-validated. Good for interaction/architecture flows between components.
- **Output B — 2D dimensioned engineering drawings (ezdxf)**: ❌ **impasse** after 8+ render iterations.

Output B is blocked by rendering-pipeline problems in `ezdxf`'s SVG/matplotlib backends that make blind iteration unproductive. The rest of the tool (patent search, Mermaid schematics, patent-drawing retrieval) is unblocked and validated. This spec records the impasse, decides the path forward, and defines the v1 scope so implementation planning can proceed without waiting on the rendering pipeline.

### Root causes of the Output B impasse

| # | Approach tried | Result |
|---|---|---|
| 1 | SVG backend, `EZDXF` default dimstyle | Dim text 25 mm on a 32 mm drawing — numbers bigger than the brick |
| 2 | Fixed `dimtxt=2.0mm` | Numbers drifting left/top, drawing shifted right, left edge clipped |
| 3 | All-positive coordinates | Same problem |
| 4 | Fixed page + `fit_page=True` | ~10% empty space on left |
| 5 | `fit_page=False` + `scale=1.0` + `TOP_LEFT` | Coordinates outside viewBox — broke mapping |
| 6 | Auto-fit + ImageMagick `-trim` | SVG had NO `<text>` elements (text rendered as vector paths) — can't debug placement |
| 7 | Matplotlib backend | Text native but output quality "pas terrible" |
| 8 | Simplified to single rectangle + 2 dims, matplotlib, `bbox_inches="tight"` | Drawing visible but sizing/proportions still off; user rejected |

Underlying causes:

1. **SVG backend renders all text as vector paths** — no `<text>` elements, making placement/layout debugging impossible via DOM inspection.
2. **Auto-fit page calculation is broken for dimensioned drawings** — huge empty space, content shifted, even with all-positive coordinates and explicit page size.
3. **Dimstyle configuration is fragile** — `DimStyle` objects have no `.update()`; overrides must be passed as a dict to each `add_linear_dim()` call. ACI color 7 = WHITE (not auto-black-on-white), so without a `Frontend` color config everything renders invisible on white.
4. **No visual feedback loop** — the browser companion server was down for most of the session, and observer subagents kept getting cancelled. Iterating blind on visual output is unproductive.
5. **Tutorial examples are trivial** (single line + one dimension); the official docs have no gallery of real rendered output to calibrate against.

### Alternatives considered for Output B

| Alternative | Verdict |
|---|---|
| **1. Defer Output B to v2** | ✅ **Recommended** — unblocks the rest of the tool; v2 can revisit once the rendering pipeline is proven. |
| 2. Switch rendering library | Schemdraw (circuit schematics only — too narrow), draw.io/Excalidraw (no programmatic dimension support), custom SVG wrapper (reinvents dimension rendering), CadQuery/build123d (~500 MB OpenCascade dependency — too heavy for a chat tool). None clearly better than ezdxf for the use case. |
| 3. Fix the visual feedback loop first | Worth doing as a prerequisite for any v2 work, but does not unblock v1. |
| 4. `text-to-cad` approach (LLM writes ezdxf Python directly) | Sidesteps wrapper complexity but is **unsafe** for an OpenWebUI tool (arbitrary code execution). Rejected. |

---

## Goals

### Primary goal
Ship `engineer` v1 with the validated, unblocked capabilities so users can search patents and get visual schematics in chat.

### v1 scope (this spec)
- **Patent search** via EPO OPS (Open Patent Services) — free, OAuth2, returns biblio/abstract/claims/drawings/CPC/family. 4 GB/week quota (needs caching).
- **CPC classification browsing** (~250k categories, F = mechanical engineering prefixes).
- **Patent drawing retrieval** — TIFF → PNG conversion for in-chat display.
- **Mermaid sequence diagrams** (Output A) — validated, user-accepted.
- **Tool surface (5 methods):** `search_patents`, `get_patent`, `get_patent_drawing`, `browse_cpc`, `generate_schematic`.

### Explicitly out of v1 scope (deferred to v2)
- 2D dimensioned engineering drawings via ezdxf (Output B).
- Any rendering pipeline that depends on the broken ezdxf SVG/matplotlib auto-fit + dimstyle behavior.
- The `text-to-cad` "LLM writes Python" approach (unsafe for an OpenWebUI tool).

### Non-goals
- 3D CAD generation (CadQuery/build123d) — too heavy.
- Replacing Mermaid for interaction/architecture flows.
- Re-evaluating the patent API choice (EPO OPS is validated).

---

## Approach

### Decision
**Defer Output B (2D dimensioned drawings) to v2.** Ship `engineer` v1 with patent search + Mermaid schematics + patent-drawing retrieval only.

Rationale: Output A is validated and user-accepted; the patent search and drawing-retrieval paths are independent of the rendering pipeline; the ezdxf impasse is a rendering-pipeline problem, not a tool-design problem. Blocking the whole tool on Output B would delay validated value. v2 can revisit Output B once a stable visual feedback loop exists and the rendering pipeline is proven on a trivial case.

### v1 architecture
A new tool plugin `plugins/tools/engineer/` mirroring the `json2docx` / `scisearch` pattern:

```
plugins/tools/engineer/
├── __init__.py            # re-exports Tools
├── engineer.py            # Tools class + Valves + async methods
├── test_unit.py           # unit tests (no network)
└── test_integration.py    # integration tests (EPO OPS, optional)
```

- **Module docstring header** declaring `title`, `author`, `description`, `requirements`, `version` (per AGENTS.md plugin architecture).
- **`class Tools:`** with nested `class Valves(BaseModel)` for user-configurable settings (EPO OPS OAuth2 credentials, cache TTL, default result count).
- **`__init__`** creates `self.valves = self.Valves()` and `self.session = curl_cffi.requests.Session(impersonate="chrome120")` (never `requests.Session()` — per AGENTS.md HTTP client policy).
- **Async methods** become tool calls (naming + docstring is enough; no decorator).
- **HTTP client:** `curl_cffi.AsyncSession` for all outbound calls, with explicit `timeout` on every call.
- **Caching:** module-level dict keyed by (endpoint, query, params) with TTL, mirroring `scisearch._provider_cache` — EPO OPS has a 4 GB/week quota.
- **Errors:** all user-facing errors route through `plugins/functions/error_handler/error_handler.py`.

### v1 tool surface (5 methods)

| Method | Purpose | Notes |
|---|---|---|
| `search_patents(query, max_results, cpc_prefix)` | Search EPO OPS by keyword + optional CPC prefix. Returns biblio list (id, title, applicant, date, CPC codes). | Caches results; respects quota. |
| `get_patent(patent_id)` | Fetch full patent record: biblio, abstract, claims, drawings list, CPC, family. | Caches per patent_id. |
| `get_patent_drawing(patent_id, drawing_number)` | Retrieve a patent drawing (TIFF from EPO) and convert to PNG for in-chat display. | TIFF → PNG via Pillow; returns image data the model can embed. |
| `browse_cpc(prefix)` | List CPC subcategories under a prefix (e.g. `F16` → fastenings). | Static CPC tree or EPO CPC API. |
| `generate_schematic(spec, diagram_type)` | Generate a Mermaid sequence/flow diagram from a JSON spec. | Output A — validated. Returns Mermaid source + rendered SVG/HTML. |

### Sync registration
- Add `"engineer"` to `M3LLM_REQUIRED_TOOL_IDS` in `scripts/sync_plugins.py` (line ~1625) so the m3llm workspace model can call it.
- Public visibility is automatic per-plugin via `ensure_tool_access()` — no extra step.
- Add the tool to the system prompt catalog (`config/SYSTEM_PROMPT.md`) as a flat index entry pointing to the tool by name (per the context-economy rule — usage rules live in the docstring, not duplicated in the prompt).

### v2 prerequisites (deferred)
Before any v2 work on Output B:
1. **Re-establish a stable visual feedback loop** — a working browser companion server or a reliable observer subagent path. Blind rendering iterations are unproductive.
2. **Prove the ezdxf rendering pipeline on a trivial case first** — single rectangle + 2 dimensions, with a DOM-inspectable SVG (`<text>` elements present). If the SVG backend cannot produce `<text>` elements, switch to the matplotlib backend and accept its quality, or build a minimal custom SVG wrapper for dimension rendering.
3. **Calibrate against a real rendered gallery** — find or produce a set of reference dimensioned drawings to calibrate dimstyle + page-fit expectations against.
4. Only then add a `generate_dimensioned_drawing` method to `engineer` (or a sibling `technical_drawing` tool).

---

## Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| EPO OPS OAuth2 token management is fragile in a long-lived tool instance | Medium | Medium | Cache token with expiry; refresh lazily on 401; never store credentials in code — use Valves. |
| 4 GB/week EPO OPS quota exceeded | Medium | High | Aggressive caching (module-level dict + TTL); cap `max_results`; document quota in docstring. |
| TIFF → PNG conversion fails for some patent drawings | Medium | Medium | Fall back to returning the raw TIFF URL with a note; route errors through `error_handler`. |
| Mermaid rendering in OpenWebUI chat is inconsistent across browsers | Low | Low | Output A already validated in chat; keep Mermaid source as the canonical output so it degrades gracefully. |
| Users expect dimensioned drawings in v1 and are disappointed | Medium | Medium | Docstring + system-prompt catalog entry clearly state v1 produces schematics (Mermaid) and patent drawings, not dimensioned CAD. Set expectations. |
| v2 never happens because the rendering pipeline is never proven | Medium | Low | v1 delivers validated value on its own; Output B is a nice-to-have, not a blocker. |
| `python-epo-ops-client` / `patent_client` library API changes or is unmaintained | Low | Medium | Pin versions in `requirements:`; prefer direct EPO OPS REST calls via `curl_cffi` if the client proves unreliable. |

---

## Validation

### v1 acceptance criteria
- [ ] `plugins/tools/engineer/engineer.py` exists with the module docstring header, `Tools` class, `Valves`, and the 5 async methods.
- [ ] `plugins/tools/engineer/__init__.py` re-exports `Tools`.
- [ ] `"engineer"` added to `M3LLM_REQUIRED_TOOL_IDS` in `scripts/sync_plugins.py`.
- [ ] `plugins/tools/engineer/test_unit.py` passes (`pytest plugins/tools/engineer/test_unit.py`) — covers Valves defaults, caching, TIFF→PNG conversion logic (mocked), Mermaid spec → source rendering, error routing.
- [ ] `plugins/tools/engineer/test_integration.py` passes when EPO OPS credentials are present (skipped otherwise) — covers `search_patents`, `get_patent`, `get_patent_drawing` against the live API.
- [ ] All outbound HTTP uses `curl_cffi` (no `requests` imports).
- [ ] All user-facing errors route through `plugins/functions/error_handler/error_handler.py`.
- [ ] System prompt catalog (`config/SYSTEM_PROMPT.md`) lists `engineer` as a flat index entry.

### E2E browser test (mandatory per AGENTS.md)
After deploy, run on https://m3llm.cafe:
- [ ] **Happy path:** a query that forces the model to call `search_patents` (e.g. "cherche-moi des brevets sur les embragues centrifuges") → tool is invoked, returns biblio list, model uses the results in its answer.
- [ ] **Edge case:** a query with a CPC prefix filter (e.g. "brevets F16") → `browse_cpc` or `search_patents` with CPC prefix returns filtered results.
- [ ] **Drawing retrieval:** a query that triggers `get_patent_drawing` → a patent drawing image appears in chat (TIFF→PNG conversion worked).
- [ ] **Mermaid schematic:** a query that triggers `generate_schematic` → a Mermaid diagram renders in chat (Output A path).
- [ ] **Tool-not-found regression:** no `Error: Tool "engineer" not found.` — confirms sync registered the plugin and `M3LLM_REQUIRED_TOOL_IDS` is correct.

### v2 re-evaluation gate (not in v1 scope)
Before starting v2 Output B work, confirm:
- [ ] A stable visual feedback loop exists (browser companion server or reliable observer subagent).
- [ ] A trivial ezdxf rendering case (single rectangle + 2 dims) produces a DOM-inspectable SVG with `<text>` elements, OR a decision to switch to matplotlib/custom SVG is documented.
- [ ] A reference gallery of dimensioned drawings exists to calibrate against.

---

## References

- Issue: https://github.com/ankaboot-source/m3llm/issues/146
- ezdxf: https://github.com/mozman/ezdxf (MIT, PyPI 1.4.4)
- text-to-cad (reference for ezdxf usage, rejected approach): https://github.com/earthtojake/text-to-cad
- EPO OPS: https://www.epo.org/searching-for-patents/data/web-services/ops.html
- `python-epo-ops-client`: https://github.com/gsong/python-epo-ops-client
- Closest analog tool in this repo: `plugins/tools/scisearch/` (search + PDF download pattern)
- Plugin architecture rules: `AGENTS.md` § Plugin Architecture, § Adding a new tool — checklist