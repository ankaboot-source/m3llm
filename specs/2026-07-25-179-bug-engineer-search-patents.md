# Spec: bug(engineer) — `search_patents` returns HTTP 404 from EPO OPS

- **Issue:** [ankaboot-source/m3llm#179](https://github.com/ankaboot-source/m3llm/issues/179)
- **Branch:** `looper/planner/179-bug-engineer-search-patents`
- **Base:** `main`
- **Date:** 2026-07-25
- **Scope:** `plugins/tools/engineer/engineer.py` + `plugins/tools/engineer/test_unit.py`

---

## Problem

The `engineer` tool's `search_patents` method returns an HTTP 404 with an empty body from EPO OPS for **any** query:

```json
{"error": "EPO OPS search failed: HTTP Error 404: "}
```

Reproduction (m3llm OpenWebUI chat): invoke `search_patents` with `query="FPV drone quadcopter"`, `max_results=10`.

A 404 with an **empty** body is the signature of a request that never reached the OPS application layer — it was rejected by the front-door router because the URL does not match a registered v3.2 route. OPS-side 404s (`CLIENT.NotFound`, `SERVER.EntityNotFound`) always return a fault XML/JSON body; an empty body means the path itself is wrong.

### Root cause (confirmed by code inspection)

`plugins/tools/engineer/engineer.py:28`:

```python
OPS_BASE = "https://ops.epo.org/3.2/rest"
```

The correct EPO OPS v3.2 data-plane base is **`https://ops.epo.org/3.2/rest-services`** (the `-services` segment is mandatory and is baked into the OpenAPI 3.0 `servers` entry and the reference Python client `python-epo-ops-client` constant `__service_url_prefix__`).

This single constant feeds **four** endpoint constants derived from it:

| Constant (line) | Built as | Resolves to (current, wrong) | Should be |
|---|---|---|---|
| `OPS_SEARCH` (30) | `OPS_BASE + "/published-data/search"` | `https://ops.epo.org/3.2/rest/published-data/search` | `https://ops.epo.org/3.2/rest-services/published-data/search` |
| `OPS_PUBLICATION` (31) | `OPS_BASE + "/published-data/publication/epodoc"` | `https://ops.epo.org/3.2/rest/published-data/publication/epodoc` | `https://ops.epo.org/3.2/rest-services/published-data/publication/epodoc` |
| `OPS_IMAGES` (32) | `OPS_BASE + "/published-data/images"` | `https://ops.epo.org/3.2/rest/published-data/images` | `https://ops.epo.org/3.2/rest-services/published-data/images` |
| `OPS_CPC` (33) | `OPS_BASE + "/classification/cpc"` | `https://ops.epo.org/3.2/rest/classification/cpc` | `https://ops.epo.org/3.2/rest-services/classification/cpc` |

So **all four data-plane methods** (`search_patents`, `get_patent`, `get_patent_drawing`, `browse_cpc`) hit a non-existent route and 404. The bug is not specific to `search_patents` — it is just the first one a user hits.

The OAuth token endpoint is **correct** and unaffected:

```python
OPS_TOKEN_URL = "https://ops.epo.org/3.2/auth/accesstoken"   # line 29 — correct
```

`/3.2/auth/` is the right OAuth prefix (separate from `/3.2/rest-services/`). Token acquisition succeeds; only the data-plane calls 404. This also rules out the "missing bearer token" hypothesis from the issue — if the token were missing, OPS would return 401/403 with a fault body, not a 404 with an empty body.

### Why the regression slipped past tests

`test_unit.py` mocks `async_session.get` with `AsyncMock(return_value=resp)` and only asserts on `call_args.kwargs["params"]["q"]` and `["Range"]` — it **never asserts the URL** (the first positional arg / `url` kwarg). So a wrong base URL produces green tests. The acceptance criteria explicitly require closing this gap.

---

## Goals

1. **Fix the 404:** `search_patents` returns a JSON list of matching patents (biblio + abstract + CPC) for `FPV drone quadcopter` and other generic queries in the m3llm chat.
2. **Fix the whole tool, not just search:** `get_patent`, `get_patent_drawing`, and `browse_cpc` use the same broken `OPS_BASE` and must also start working (they are currently 404-ing silently too).
3. **Prevent recurrence:** a unit test asserts the **exact** search URL construction so a base-URL typo is caught locally, plus a mocked-200 round-trip test that exercises the full request shape.
4. **No regressions:** the other `engineer` methods keep their current behavior and signatures; `generate_schematic` (pure Mermaid, no HTTP) is untouched.

---

## Approach

### Fix (one line + tests)

**File:** `plugins/tools/engineer/engineer.py:28`

```python
# Before
OPS_BASE = "https://ops.epo.org/3.2/rest"
# After
OPS_BASE = "https://ops.epo.org/3.2/rest-services"
```

That is the entire production fix. `OPS_SEARCH`, `OPS_PUBLICATION`, `OPS_IMAGES`, and `OPS_CPC` all derive from `OPS_BASE` and become correct automatically. No other URL-building logic changes.

### Tests (close the assertion gap)

**File:** `plugins/tools/engineer/test_unit.py`

Add to `TestSearchPatents`:

1. **URL assertion test** — assert the first positional arg passed to `session.get` is exactly `https://ops.epo.org/3.2/rest-services/published-data/search`. This is the regression guard: any future base-URL typo fails locally.
2. **Mocked-200 round-trip test** — already exists (`test_search_builds_cql_and_parses`); extend it (or add a sibling) to also assert the full request shape: URL + `params={"q": ..., "Range": "1-N"}` + `headers={"Authorization": "Bearer <token>", "Accept": "application/json"}` when credentials are set. This exercises the auth-header attachment path the issue flagged as a suspect.
3. **CQL URL-encoding sanity** — assert that a query containing spaces and quotes (e.g. `FPV drone "quadcopter"`) is passed via `params["q"]` and that `curl_cffi` is responsible for encoding (i.e. the raw CQL string is what we pass, not a pre-encoded one). This documents the encoding contract.

Add a parallel URL-assertion test for `browse_cpc` (it uses `OPS_CPC`) and `get_patent` (it uses `OPS_PUBLICATION`) so the same class of bug is guarded for all four endpoints, not just search. These are one-line assertions on `call_args.args[0]`.

### What is explicitly NOT in scope

- No change to the OAuth flow, token cache, or `_auth_headers()`.
- No change to CQL clause construction (`ta=`, `cpc=`, `pa=`, `pd within`).
- No change to response parsing (`_parse_search_results`, `_fill_biblio`, etc.).
- No new throttling/`X-Throttling-Control` handling (separate concern; the issue does not report throttling, and adding it would expand scope). The librarian research documents the throttling contract for a future hardening task, but it is out of scope here.
- No change to `generate_schematic` (no HTTP).
- No `.env` / valve changes — `epo_consumer_key`/`epo_consumer_secret` already exist and the token endpoint already works.

---

## Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| The fix is too small and someone "improves" it into a refactor, reintroducing a typo. | Low | The one-line diff + URL-assertion tests make the intent obvious and guarded. |
| `browse_cpc` top-level (empty code) returns hardcoded `CPC_SECTIONS` without HTTP — a URL test for it is meaningless at the top level. | Medium | Only assert the URL for the non-empty-code branch (`browse_cpc("F16")`), which does hit `OPS_CPC`. The top-level branch is already covered by `test_top_level_returns_nine_sections`. |
| EPO OPS may deprecate `/3.2` in the future (as it did `/3.0`). | Low (future) | The base is a single module constant; a future bump is a one-line change. Not addressed now. |
| Anonymous (no-key) calls: OPS allows a small anonymous quota for some endpoints but search requires auth. If the deployed valves have no keys, search will 401, not 404. | Out of scope | The issue reports a 404, not 401, confirming keys are configured in prod and the only bug is the URL. The fix does not change auth behavior. |
| `curl_cffi` `params` encoding of CQL: if the library double-encodes a pre-encoded string, queries break. | Low | The existing `test_search_builds_cql_and_parses` already passes a raw CQL string in `params["q"]` and asserts the raw form is preserved — confirming `curl_cffi` handles encoding. No change needed. |

---

## Validation

### Unit (local, no network)

```bash
pytest plugins/tools/engineer/test_unit.py -v
```

**Must pass:**
- All existing tests remain green (no behavior change beyond the URL).
- New `test_search_uses_correct_ops_url` asserts `session.get` called with `https://ops.epo.org/3.2/rest-services/published-data/search`.
- New `test_search_attaches_bearer_token_when_credentials_set` asserts `Authorization: Bearer ...` header when `epo_consumer_key`/`epo_consumer_secret` are set.
- New `test_browse_cpc_uses_correct_ops_url` and `test_get_patent_uses_correct_ops_url` assert the corrected base for the other two data-plane endpoints.

### Integration (optional, requires EPO OPS credentials)

If `EPO_CONSUMER_KEY` and `EPO_CONSUMER_SECRET` are available in the local env:

```bash
pytest plugins/tools/engineer/test_integration.py -v -k search
```

A live `search_patents("FPV drone quadcopter", max_results=10)` must return `{"count": >=0, "patents": [...]}` with no `error` key. (Count may be 0 for very narrow queries, but the call must not 404.)

### Functional E2E (browser, post-deploy) — per AGENTS.md

After the fix is merged and `sync_plugins.yml` completes (changed paths: `plugins/**` → ~5 min wait + 2-3 min background sync), run on `https://m3llm.cafe`:

1. **Happy path:** In a fresh chat, type a query that forces `search_patents`, e.g. *"cherche-moi des brevets sur les drones FPV quadcopter"*. Verify: tool is invoked (`Exploring engineer`), returns a patent list, model uses the results in its answer. Screenshot for the record.
2. **Edge case:** A query that should return 0 results (e.g. a nonsense string like `"zzqxqzzq"`) — verify the tool returns `{"count": 0, "patents": []}` and the model handles it gracefully, not a 404 error.
3. **Sibling-method regression:** A query forcing `browse_cpc` (e.g. *"montre-moi la hiérarchie CPC de la section F mécanique"*) — verify it returns the hierarchy, confirming the shared `OPS_BASE` fix did not break the other endpoints.

Do **not** mark the issue resolved until at least the happy-path E2E passes.

### Acceptance criteria mapping

| Issue criterion | Covered by |
|---|---|
| `search_patents` returns results for `FPV drone quadcopter` | E2E happy path + integration test |
| Unit test exercises search URL construction + mocked 200 | `test_search_uses_correct_ops_url` + existing `test_search_builds_cql_and_parses` |
| Other `engineer` methods still work | URL-assertion tests for `get_patent`/`browse_cpc` + E2E sibling-method check; `get_patent_drawing` covered by existing TIFF→PNG test (URL derives from same fixed `OPS_BASE`) |

---

## References

- **EPO OPS Reference Guide PDF v1.3.20** — §2.3 (headers), §2.4 (error codes incl. 404 variants), §3.1 (published-data services), §3.1.1 (bibliographic search). The `servers` entry pins the base to `https://ops.epo.org/3.2/rest-services`.
- **OpenAPI 3.0 spec for OPS v3.2** — `servers: [{url: https://ops.epo.org/3.2/rest-services}]`, `tokenUrl: https://ops.epo.org/3.2/auth/accesstoken`.
- **`python-epo-ops-client`** (reference Python client) — `__service_url_prefix__ = "https://ops.epo.org/3.2/rest-services"`, `__auth_url__ = "https://ops.epo.org/3.2/auth/accesstoken"`.
- **Issue context:** `engineer` shipped in #174; kind-code parser fix included. 404-with-empty-body = wrong path (router-level), not auth (which would be 401/403 with a fault body).