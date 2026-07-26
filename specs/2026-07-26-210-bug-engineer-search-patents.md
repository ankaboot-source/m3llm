# Spec: bug(engineer) — `search_patents` returns HTTP 403 from EPO OPS (auth failure)

- **Issue:** [ankaboot-source/m3llm#210](https://github.com/ankaboot-source/m3llm/issues/210)
- **Branch:** `looper/planner/210-bug-engineer-search-patents`
- **Base:** `main`
- **Date:** 2026-07-26
- **Scope:** `plugins/tools/engineer/engineer.py` + `plugins/tools/engineer/test_unit.py` + `config/.env.example` + `scripts/generate_env.sh`
- **Supersedes:** spec #179 (`specs/2026-07-25-179-bug-engineer-search-patents.md`, PR #182) — that spec diagnosed the 404 (wrong base URL) and is now stale; the URL is fixed (#185) but auth was never wired.

---

## Problem

The `engineer` tool's `search_patents` method returns HTTP 403 with an empty body from EPO OPS for any query:

```json
{"error": "EPO OPS search failed: HTTP Error 403: "}
```

Reproduction (issue #210): invoke `search_patents` with `query="coffee"`, `max_results=10`.

A 403 from EPO OPS means the request reached the application layer (the URL is correct — the 404 base-URL bug from #179 was fixed in #185) but was rejected for **lack of valid authentication**. EPO OPS requires an OAuth2 bearer token obtained via the `client_credentials` grant; the search endpoint does not allow anonymous access.

### Root cause (confirmed by code inspection)

The OAuth2 token-exchange code **exists and is correct** (`_get_token`, `engineer.py:120-165`), but it is **never activated** because the credentials are never populated:

1. **`Valves` default to empty** (`engineer.py:84-91`):
   ```python
   epo_consumer_key: str = Field(default="", description="EPO OPS consumer key ...")
   epo_consumer_secret: str = Field(default="", description="EPO OPS consumer secret ...")
   ```
2. **No env-var fallback.** `__init__` (`engineer.py:75-81`) creates `self.valves = self.Valves()` and stops. There is no `load_from_env()` and no `os.environ.get("EPO_OPS_KEY")` / `os.environ.get("EPO_OPS_SECRET")` anywhere in the file. Contrast with the canonical pattern in `gardener.py:917-923`:
   ```python
   def load_from_env(self):
       env_key = os.environ.get("TREFLE_API_KEY", "").strip()
       if env_key:
           self.trefle_api_key = env_key
   ```
   and `json2docx.py:271` (`self.valves.supabase_url or os.environ.get("SUPABASE_URL", "")`). The `engineer` tool is the only HTTP tool in the catalog with credentials that has **no** env fallback.
3. **`_get_token()` short-circuits on empty credentials** (`engineer.py:130-133`):
   ```python
   if not key or not secret:
       return None
   ```
   → `_auth_headers()` returns `{}` (`engineer.py:167-172`) → the search request goes out with **no `Authorization` header** → EPO OPS returns 403.
4. **No deploy-side wiring.** `config/.env.example` has no `EPO_OPS_KEY`/`EPO_OPS_SECRET` entries, and `scripts/generate_env.sh` does not inject them from GitHub Secrets. So even if an operator set `EPO_OPS_KEY` as a GitHub secret, it would never reach the container environment, and even if it did, the code would not read it.

The net effect: in every environment (local dev and prod), `search_patents` runs anonymous, and EPO OPS rejects it with 403. The token-exchange code path is dead code in practice.

### Secondary defect: silent auth-failure masking

`_get_token()`'s exception handler (`engineer.py:163-165`) swallows **all** token-endpoint failures and returns `None`:

```python
except Exception:
    # Anonymous fallback: caller proceeds without Authorization header.
    return None
```

This makes a **rejected credential** (wrong key/secret → 400/401 from the token endpoint) indistinguishable from **no credentials configured**. In both cases the data-plane call goes out anonymous and 403s with the same unhelpful message. An operator debugging the 403 cannot tell whether they forgot to set the env vars or set them wrong. This must be fixed alongside the primary root cause so the error path is actionable.

### Why the regression slipped past tests

`test_unit.py` `TestTokenHandling` only covers the happy path (credentials set → token cached) and the anonymous path (no credentials → `None`). It never asserts:
- that env vars populate the Valves (the env-fallback path did not exist to test), or
- that a token-endpoint failure surfaces a distinct, actionable error instead of silently degrading to anonymous.

The `test_search_http_error` test asserts only that *any* exception produces an `error` key — it does not distinguish 403-with-no-creds from 500-with-creds. So the 403 regression (anonymous mode in prod) produced green tests.

---

## Goals

1. **Fix the 403:** `search_patents` authenticates with EPO OPS via the OAuth2 `client_credentials` flow and returns a JSON list of matching patents for `coffee` and other queries in the m3llm chat.
2. **Wire credentials end-to-end:** an operator can set `EPO_OPS_KEY`/`EPO_OPS_SECRET` as GitHub Secrets → `generate_env.sh` writes them to `.env` → the container env has them → `engineer.Valves.load_from_env()` reads them → `_get_token()` exchanges them for a bearer token → search requests carry `Authorization: Bearer <token>`.
3. **Fix the whole tool, not just search:** `get_patent`, `get_patent_drawing`, and `browse_cpc` share the same `_auth_headers()` path and are currently anonymous too — they must also start authenticating.
4. **Make auth failures actionable:** a rejected credential (token endpoint returns 400/401) produces a distinct, user-facing error routed through `error_handler` that says the credentials are rejected — not a silent anonymous fallback that 403s with an empty body. A missing-credential state produces a distinct message saying credentials are not configured.
5. **Prevent recurrence:** unit tests assert (a) env-var fallback populates Valves, (b) token-endpoint failure surfaces a distinct error, (c) 403 from the data plane maps to an actionable "credentials not configured or rejected" message.
6. **No regressions:** the other `engineer` methods keep their current behavior and signatures; `generate_schematic` (pure Mermaid, no HTTP) is untouched; the token cache and lock logic are unchanged.

---

## Approach

### Fix 1 — Env-var fallback in `Valves` (canonical gardener pattern)

**File:** `plugins/tools/engineer/engineer.py`

Add a `load_from_env()` method to `Valves` and call it from `Tools.__init__`, mirroring `gardener.py:917-923`:

```python
class Valves(BaseModel):
    epo_consumer_key: str = Field(default="", description="EPO OPS consumer key (OAuth2 client id). Register at developers.epo.org. Empty => anonymous (very low quota).")
    epo_consumer_secret: str = Field(default="", description="EPO OPS consumer secret (OAuth2 client secret). Pair with epo_consumer_key.")
    # ... other valves unchanged ...

    def load_from_env(self):
        """Populate credentials from the environment if valves are empty.

        Valve values (set via OpenWebUI admin UI) take priority over env vars,
        mirroring the gardener/json2docx pattern. Env vars are the deploy-time
        channel (GitHub Secrets -> generate_env.sh -> container env).
        """
        env_key = os.environ.get("EPO_OPS_KEY", "").strip()
        if env_key and not self.epo_consumer_key:
            self.epo_consumer_key = env_key
        env_secret = os.environ.get("EPO_OPS_SECRET", "").strip()
        if env_secret and not self.epo_consumer_secret:
            self.epo_consumer_secret = env_secret
```

And in `__init__`:

```python
def __init__(self):
    self.valves = self.Valves()
    self.valves.load_from_env()   # <-- new line
    self.session = Session(impersonate="chrome120")
    self.session.headers.update({"User-Agent": "M3LLM-Engineer/0.1"})
    self.async_session: Optional[AsyncSession] = None
```

Add `import os` to the imports at the top of the file (currently absent — `engineer.py` imports `base64`, `io`, `json`, `threading`, `time` but not `os`).

**Env var names:** `EPO_OPS_KEY` and `EPO_OPS_SECRET` — matching the names the issue investigation pointers specify. These are the canonical names used in the issue body and are consistent with the repo's `UPPERCASE_API_KEY` convention (`TREFLE_API_KEY`, `OPENWEATHER_API_KEY`, `OPENALEX_API_KEY`).

### Fix 2 — Surface auth failures distinctly (stop silent anonymous fallback)

**File:** `plugins/tools/engineer/engineer.py`

Replace the bare `except Exception: return None` in `_get_token()` (`engineer.py:163-165`) with logic that distinguishes three states:

1. **No credentials configured** → return `None` (anonymous mode is intentional; the data-plane 403 error message will say "credentials not configured").
2. **Credentials configured but token endpoint rejected them** (400/401/non-2xx) → raise a distinct exception that the caller catches and turns into an actionable error. Do **not** silently fall back to anonymous — that hides the real problem.
3. **Token endpoint unreachable** (network/timeout) → return `None` and let the data-plane call fail with its own error (existing behavior; a transient network blip should not be fatal if anonymous quota exists).

Concretely, change `_get_token()` to return `Optional[str]` as today but set an instance flag `self._auth_error: Optional[str]` when the token endpoint explicitly rejects credentials (HTTP 400/401). Then `_auth_headers()` and the data-plane methods check this flag and return an actionable error via `_err()` instead of proceeding anonymous.

Minimal shape:

```python
def _get_token(self) -> Optional[str]:
    key = self.valves.epo_consumer_key
    secret = self.valves.epo_consumer_secret
    if not key or not secret:
        return None  # anonymous mode (intentional)
    # ... cache fast-path unchanged ...
    with _token_lock:
        # ... cache re-check unchanged ...
        try:
            resp = self.session.post(
                OPS_TOKEN_URL,
                data={"grant_type": "client_credentials"},
                auth=(key, secret),
                timeout=self.valves.request_timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            token = data.get("access_token")
            expires_in = int(data.get("expires_in", 3600))
            _token_cache[cache_key] = (token, now + expires_in)
            self._auth_error = None
            return token
        except Exception as e:
            # Distinguish "credentials rejected" (400/401) from "network error".
            status = getattr(resp, "status_code", None) if 'resp' in dir() else None
            if status in (400, 401):
                self._auth_error = (
                    "EPO OPS credentials rejected by the token endpoint "
                    f"(HTTP {status}). Check EPO_OPS_KEY / EPO_OPS_SECRET."
                )
                return None  # caller checks _auth_error and bails
            # Transient/network: allow anonymous fallback.
            self._auth_error = None
            return None
```

Then in each data-plane method (`search_patents`, `get_patent`, `get_patent_drawing`, `browse_cpc`), right after `headers = self._auth_headers()`, add:

```python
if self._auth_error:
    return self._err(self._auth_error)
```

Initialize `self._auth_error: Optional[str] = None` in `__init__`.

**Error routing:** the `_err()` JSON `{"error": "..."}` is already the shape `error_handler` translates — no change to the filter. The new messages are bilingual-friendly (the `error_handler` filter handles translation of generic error strings).

### Fix 3 — Deploy-side wiring (`.env.example` + `generate_env.sh`)

**File:** `config/.env.example`

Add after the `OPENWEATHER_API_KEY=` block (or in a new "EPO OPS" section):

```env
# EPO Open Patent Services (OPS) — used by the engineer tool for patent search.
# Register a free app at https://developers.epo.org/ to get consumer key + secret.
EPO_OPS_KEY=
EPO_OPS_SECRET=
```

**File:** `scripts/generate_env.sh`

Add two lines to the heredoc that writes `.env` (after `SEARXNG_SECRET=...`):

```bash
EPO_OPS_KEY='${EPO_OPS_KEY:-}'
EPO_OPS_SECRET='${EPO_OPS_SECRET:-}'
```

And add `EPO_OPS_KEY`, `EPO_OPS_SECRET` to the comment block listing the env vars injected by CI (lines 4-16).

This makes the GitHub Secrets → container env channel work. The actual secret values are set as GitHub Secrets by the operator (out of code scope — see Operational prerequisites below).

### Tests (close the assertion gap)

**File:** `plugins/tools/engineer/test_unit.py`

Add to `TestTokenHandling`:

1. **`test_load_from_env_populates_valves`** — set `EPO_OPS_KEY`/`EPO_OPS_SECRET` via `monkeypatch.setenv`, construct `Tools()`, assert `valves.epo_consumer_key`/`epo_consumer_secret` are populated. Mirror `gardener/test_unit.py:156-164`.
2. **`test_load_from_env_does_not_override_valves`** — when valves are already set (non-empty), env vars do not overwrite them (valve priority > env).
3. **`test_get_token_surfaces_auth_rejection`** — mock `session.post` to return a 401; assert `_get_token()` returns `None` AND sets `self._auth_error` to a message mentioning "credentials rejected" / "EPO_OPS_KEY".
4. **`test_get_token_network_error_stays_anonymous`** — mock `session.post` to raise `ConnectionError`; assert `_get_token()` returns `None` and `self._auth_error` is `None` (transient errors do not poison the auth state).

Add to `TestSearchPatents`:

5. **`test_search_returns_actionable_error_when_no_credentials`** — with empty valves and no env vars, assert `search_patents` returns an error JSON whose message mentions "credentials not configured" (not the generic "HTTP Error 403: "). This is the user-facing regression guard for the issue.
6. **`test_search_returns_actionable_error_when_credentials_rejected`** — set valves with bogus key/secret, mock `_auth_error` to the rejection message, assert `search_patents` returns the rejection message (does not proceed anonymous and 403).
7. **`test_search_attaches_bearer_token_when_credentials_set`** — set valves, mock `_get_token` to return `"abc"`, assert `session.get` called with `headers={"Authorization": "Bearer abc", "Accept": "application/json"}`. This is the test the #179 spec called for but was not implemented; it directly guards the auth-header attachment path.

### What is explicitly NOT in scope

- No change to the OAuth flow logic beyond the exception-handling branch (token cache, lock, refresh-before-expiry all unchanged).
- No change to CQL clause construction or response parsing.
- No change to `generate_schematic` (no HTTP).
- No new throttling/`X-Throttling-Control` handling (separate concern; the issue does not report throttling).
- No change to `M3LLM_REQUIRED_TOOL_IDS` (the `engineer` tool is already registered at `sync_plugins.py:1644`).
- No change to the system prompt catalog (`config/SYSTEM_PROMPT.md`) — the tool is already listed.
- No `test_integration.py` creation in this spec (the #146 spec called for one; it is still missing and is a separate gap). The integration test is mentioned in Validation as optional/manual.

### Operational prerequisites (out of code scope, required for prod)

These are operator tasks, not code changes. The spec documents them so the fix is actionable end-to-end:

1. **Register an EPO OPS app** at https://developers.epo.org/ to obtain a consumer key + secret.
2. **Add GitHub Secrets** `EPO_OPS_KEY` and `EPO_OPS_SECRET` to the `ankaboot-source/m3llm` repo.
3. **Add the secrets to `deploy.yml`** `env:` block for the `deploy` job (alongside `SERPER_API_KEY`, `MISTRAL_API_KEY`, etc.) so they reach `generate_env.sh` on the prod server.

Without these, the code fix alone will make the error message actionable ("credentials not configured") but search will still 403 until secrets are added. The spec's code changes are complete and mergeable regardless; the operational steps are a deploy-time concern.

---

## Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Operator forgets to add the GitHub Secrets → search still 403s after the code fix. | Medium | The new "credentials not configured" error message tells them exactly what to do. The `.env.example` entries document the required vars. The spec's Operational prerequisites section is a checklist. |
| `load_from_env()` runs in `__init__` before valves could be set by OpenWebUI admin UI → env vars always win. | Low | The `if env_key and not self.epo_consumer_key` guard gives valve values priority. OpenWebUI sets valves after construction via attribute assignment, but `load_from_env()` only fills empty valves, so a later admin-UI assignment would be overwritten on next `__init__`. In practice the tool is reconstructed per chat, so admin-UI valves persist in the DB and are reapplied — env vars only fill the gap when the DB valve is empty. This matches the gardener behavior exactly. |
| Distinguishing 400/401 from network errors in `_get_token()` requires inspecting `resp.status_code` inside the except block, but `resp` may not be assigned if `session.post` itself raised. | Medium | Guard with `getattr(resp, "status_code", None)` after checking `resp` is bound (see the minimal shape — use a local `status = None` set in a nested try, or check `resp` is defined). The implementation must handle the case where `session.post` raises before returning a response. |
| EPO OPS token endpoint returns 400 for malformed `grant_type` or wrong `Content-Type`. | Low | The existing `data={"grant_type": "client_credentials"}` + `auth=(key, secret)` is the documented contract (curl_cffi sends `Content-Type: application/x-www-form-urlencoded` for `data=`). No change to the request shape. |
| The `_auth_error` instance flag is mutated across concurrent coroutines (same `Tools` instance shared by concurrent chats). | Low | The flag is only read/written inside `_get_token()` which is guarded by `_token_lock` for the slow path; the fast path (cache hit) does not touch it. The data-plane read of `self._auth_error` is a single attribute read — Python's GIL makes this atomic. Worst case: a concurrent chat sees a stale `_auth_error` from a previous rejected attempt and bails early — but that is correct behavior (credentials are still rejected). Reset `_auth_error = None` on a successful token fetch. |
| Adding `EPO_OPS_KEY`/`EPO_OPS_SECRET` to `generate_env.sh` without the corresponding GitHub Secrets set → empty values in `.env` → `load_from_env()` reads empty → no effect. | Low | `${EPO_OPS_KEY:-}` defaults to empty; `load_from_env()` skips empty env vars. No breakage; just no auth until secrets are added. |
| `os` import added to `engineer.py` could shadow a local `os` variable. | Very Low | No existing `os` usage in the file; the import is safe. |

---

## Validation

### Unit (local, no network)

```bash
pytest plugins/tools/engineer/test_unit.py -v
```

**Must pass:**
- All existing tests remain green (no behavior change for the anonymous happy path or the cached-token path).
- New `test_load_from_env_populates_valves` — env vars populate empty valves.
- New `test_load_from_env_does_not_override_valves` — env vars do not overwrite non-empty valves.
- New `test_get_token_surfaces_auth_rejection` — 401 from token endpoint sets `_auth_error`.
- New `test_get_token_network_error_stays_anonymous` — network error does not set `_auth_error`.
- New `test_search_returns_actionable_error_when_no_credentials` — anonymous search returns "credentials not configured" (not generic 403).
- New `test_search_returns_actionable_error_when_credentials_rejected` — rejected-credential search returns the rejection message.
- New `test_search_attaches_bearer_token_when_credentials_set` — `Authorization: Bearer <token>` header attached when credentials are set.

### Integration (optional, requires EPO OPS credentials)

If `EPO_OPS_KEY` and `EPO_OPS_SECRET` are available in the local env:

```bash
pytest plugins/tools/engineer/test_integration.py -v -k search
```

A live `search_patents("coffee", max_results=10)` must return `{"count": >=0, "patents": [...]}` with no `error` key. (Count may be 0 for very narrow queries, but the call must not 403.)

If `test_integration.py` does not yet exist (it was specified in #146 but not created), this is a manual smoke test:

```bash
python -c "
import asyncio
from plugins.tools.engineer.engineer import Tools
t = Tools()
print(asyncio.run(t.search_patents('coffee', max_results=10)))
"
```

### Functional E2E (browser, post-deploy) — per AGENTS.md

After the fix is merged and `sync_plugins.yml` completes (changed paths: `plugins/**`, `config/**`, `scripts/**` → ~5 min wait + 2-3 min background sync), run on `https://m3llm.cafe`:

1. **Happy path (post-secret-setup):** In a fresh chat, type a query that forces `search_patents`, e.g. *"cherche-moi des brevets sur le café"*. Verify: tool is invoked (`Exploring engineer`), returns a patent list, model uses the results in its answer. Screenshot for the record.
2. **Edge case (pre-secret-setup or empty results):** A query that should return 0 results (e.g. a nonsense string like `"zzqxqzzq"`) — verify the tool returns `{"count": 0, "patents": []}` and the model handles it gracefully, not a 403 error. If secrets are not yet set, verify the error message says "credentials not configured" (actionable), not the old generic "HTTP Error 403: ".
3. **Sibling-method regression:** A query forcing `browse_cpc` (e.g. *"montre-moi la hiérarchie CPC de la section F mécanique"*) — verify it returns the hierarchy, confirming the shared `_auth_headers()` fix did not break the other endpoints. (`browse_cpc` top-level is static and needs no auth; the subclass branch hits `OPS_CPC` with auth.)

Do **not** mark the issue resolved until at least the happy-path E2E passes (which requires the operational prerequisites to be complete).

### Acceptance criteria mapping

| Issue criterion | Covered by |
|---|---|
| `search_patents` authenticates with EPO OPS (OAuth2 client_credentials) | `test_search_attaches_bearer_token_when_credentials_set` + E2E happy path |
| Returns patent results for `coffee` | E2E happy path + integration smoke test |
| `EPO_OPS_KEY` / `EPO_OPS_SECRET` env vars are read | `test_load_from_env_populates_valves` |
| Token exchange is implemented | Already implemented (`_get_token`); now actually activated via env fallback |
| 403 auth failure is fixed | Root cause addressed (env fallback + deploy wiring + actionable errors) |

---

## References

- **Issue:** https://github.com/ankaboot-source/m3llm/issues/210
- **EPO OPS API docs:** https://developers.epo.org/ops-v3-2-introduction
- **EPO OPS auth:** `POST /3.2/auth/accesstoken` with `grant_type=client_credentials`, consumer key/secret as Basic auth (`auth=(key, secret)` in curl_cffi). Token sent as `Authorization: Bearer <token>` on data-plane calls.
- **Previous spec (#179, stale):** `specs/2026-07-25-179-bug-engineer-search-patents.md` — diagnosed the 404 (wrong base URL), fixed in #185. Did not address auth.
- **Canonical env-fallback pattern:** `plugins/tools/gardener/gardener.py:917-923` (`Valves.load_from_env` + `os.environ.get("TREFLE_API_KEY")`). Also `plugins/tools/json2docx/json2docx.py:271` (`self.valves.x or os.environ.get("X", "")`).
- **Deploy env injection:** `scripts/generate_env.sh` — heredoc writes `.env` from GitHub Secrets via `${VAR:-}`. Adding `EPO_OPS_KEY`/`EPO_OPS_SECRET` here is the channel from GitHub Secrets to container env.
- **Error routing:** `plugins/functions/error_handler/error_handler.py` — translates `{"error": "..."}` JSON from tools into bilingual user messages. No change needed; the new actionable messages flow through the existing path.
- **Plugin architecture rules:** `AGENTS.md` § Plugin Architecture, § Adding a new tool, § Coding Rules (HTTP client policy: `curl_cffi` only, never `requests`).
- **Tool registration:** `scripts/sync_plugins.py:1644` — `"engineer"` already in `M3LLM_REQUIRED_TOOL_IDS`. No change needed.