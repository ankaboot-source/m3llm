# bug(litellm): error with max context length — context-length cascade & raw error leak

> **Issue:** [ankaboot-source/m3llm#196](https://github.com/ankaboot-source/m3llm/issues/196)
> **Date:** 2026-07-25
> **Status:** Planning spec — defines the root-cause analysis and the fix scope for the context-length fallback cascade on `m3llm.cafe`.
> **Base branch:** `main`
> **Share URL:** https://m3llm.cafe/c/38895883-7829-4b8a-aaba-782908973721

---

## Problem

A user chat on `m3llm.cafe` failed end-to-end with a raw, technical LiteLLM error instead of a friendly bilingual message. The error trace shows a **three-stage cascade**:

```
litellm.APIError: APIError: OpenAIException - Model access denied. Received Model Group=m3llm
Available Model Group Fallbacks=['m3llm-reasoning', 'm3llm-vision']
Error doing the fallback: litellm.BadRequestError: OpenrouterException -
  {"error":{"message":"This endpoint's maximum context length is 128000 tokens.
   However, you requested about 186264 tokens (148970 of text input, 4526 of tool input,
   32768 in the output)...","code":400}}. Received Model Group=m3llm-vision
Error doing the fallback: litellm.BadRequestError: OpenrouterException - {same 128000/186264 error}.
  Received Model Group=m3llm-vision
```

### Root-cause chain (reconstructed from the error + `litellm/config-litellm.yaml`)

| Stage | What happened | Why |
|---|---|---|
| 1. Primary `m3llm` group | **All 8 deployments returned "Model access denied"** (`APIError`/`OpenAIException`). | Separate upstream issue — OpenRouter key/access or all free deployments denied. NOT a context-length problem. Triggers `fallbacks`. |
| 2. Fallback → `m3llm-reasoning` | `deepseek-v4-flash` (128K ctx) and `gpt-oss-120b` (128K ctx) both rejected the 186 264-token request with a 400 context-length error. | Request is 148 970 text + 4 526 tools + 32 768 output = 186 264 tokens. Input alone (153 496) already exceeds 128K. Neither deployment has `max_input_tokens` in `model_info`, so LiteLLM has no way to know they can't fit the request. |
| 3. Fallback → `m3llm-vision` | Latency-based routing picked `nemotron-nano-12b-vl:free` (128K) first → same 400. Then `mistral-small-3.2` (128K) → same 400. | The group ALSO contains 262K/1M models (`kimi-k2.6`, `kimi-k2.7-code`, `qwen3.7-plus`, `qwen3.6-35b-a3b`) that WOULD have fit, but latency-based routing has no input-size awareness and picks the cheapest/fastest 128K free model first. |
| 4. User sees raw error | The OpenRouter 400 (`BadRequestError`/`OpenrouterException`) leaked to the user instead of a friendly bilingual message. | The `error_handler` OpenWebUI filter and `custom_callbacks.RateLimitMiddleware` patterns don't match the exact phrasing "maximum context length is 128000 tokens", and the fallback-exhaustion exception path may bypass the SSE `stream()` interception. |

### Underlying causes

1. **No pre-call context check.** `router_settings` has no `enable_pre_call_checks: true`. LiteLLM therefore cannot filter out 128K deployments before routing — it sends the request, gets a 400, and only then falls back. With `latency-based-routing`, the cheapest 128K free model is always picked first for a large request, guaranteeing the 400.

2. **No `context_window_fallbacks`.** The config only has generic `fallbacks` (fires on any error). `context_window_fallbacks` (fires only on `ContextWindowExceededError`) is not configured, even though a comment at `config-litellm.yaml:368` acknowledges the feature exists. Generic `fallbacks` route to `m3llm-reasoning` (also 128K) before `m3llm-vision`, burning two failed round-trips on models that can never serve the request.

3. **Missing `max_input_tokens` on `m3llm-reasoning` deployments.** `deepseek-v4-flash` and `gpt-oss-120b` have no `max_input_tokens` in their `model_info`. Even if `enable_pre_call_checks` were on, LiteLLM would fall back to the cost-map default (which may be wrong/missing) and still route to them.

4. **Error-message pattern gap.** The OpenRouter 400 says `"maximum context length is 128000 tokens"`. The `error_handler` filter's `PROVIDER_UNAVAILABLE_PATTERNS` has `r"context.window"` and `r"max.*tokens.*exceeded"` — neither matches "maximum context length". `BAD_REQUEST_PATTERNS` has `r"BadRequestError"` which DOES match, but only if the error reaches the filter's `outlet`/`stream` path. When all fallbacks are exhausted, LiteLLM raises an exception that may surface before OpenWebUI's filter runs, so the raw error leaks.

5. **Primary "Model access denied" (separate, out of scope for this spec).** All 8 `m3llm` deployments were denied in stage 1. This is the trigger that started the cascade but is a distinct upstream/access issue (OpenRouter key, free-tier availability, or rate-limit masquerading as access-denied). It should be investigated separately; this spec focuses on making the cascade **survivable** so that even when the primary group fails, a large request reaches a model that can actually serve it.

---

## Goals

### Primary goal
When a request exceeds the context window of the primary group's models, LiteLLM must **route it to a model that can actually serve it** (pre-call) instead of cascading through 128K models that 400, and the user must **never see a raw OpenRouter 400** — they get a friendly bilingual message if all models are exhausted.

### In-scope fixes (this spec)
1. **Enable pre-call context checks** (`router_settings.enable_pre_call_checks: true`) so LiteLLM filters out deployments whose `max_input_tokens` < request input tokens BEFORE routing.
2. **Add `max_input_tokens` to every deployment** that lacks it (notably `m3llm-reasoning`: `deepseek-v4-flash`, `gpt-oss-120b`; and any `m3llm`/`m3llm-vision` deployment missing it). This makes the pre-call check accurate.
3. **Add `context_window_fallbacks`** under `litellm_settings` so a `ContextWindowExceededError` routes directly to a group with large-context models (`m3llm-vision`, which has 262K/1M members), skipping the 128K `m3llm-reasoning` group entirely for oversized requests.
4. **Close the error-message pattern gap** in `plugins/functions/error_handler/error_handler.py` so "maximum context length" matches a context-length pattern and the user gets a friendly bilingual message when all models are exhausted.
5. **Regression tests** in `litellm/tests/` asserting: pre-call checks enabled, `max_input_tokens` present on all deployments, `context_window_fallbacks` configured, and the error_handler matches the OpenRouter context-length phrasing.

### Explicitly out of scope
- Investigating/fixing the primary "Model access denied" on the `m3llm` group (stage 1) — separate issue, needs upstream OpenRouter investigation.
- Changing `default_litellm_params.max_tokens` (32768) — that's the OUTPUT budget, correctly sized for reasoning models; the problem is INPUT overflow, not output.
- Adding new models or providers.
- Touching the LiteLLM patches (`litellm/fixes/streaming_handler.py`, `transformation.py`) — verified no-op / image-gen only, not the cause.
- OpenWebUI frontend or `custom.css` changes.

### Non-goals
- Auto-compressing the user's prompt (the OpenRouter error suggests a "context-compression plugin" — that's a bigger feature, not a bug fix).
- Replacing `latency-based-routing` — it's correct for normal-sized requests; pre-call checks just constrain its candidate set for oversized ones.
- Reducing the tool catalog size (the 4526 tool-input tokens are a contributor but shrinking tools is a product decision, not a bug fix).

---

## Approach

### Decision
**Enable LiteLLM's pre-call context check + context-window fallbacks, annotate every deployment with `max_input_tokens`, and close the error-handler pattern gap.** Four layered defenses so a large request either reaches a capable model or gets a friendly message — never a raw 400.

### Layer 1 — Pre-call context check (prevents the 400 entirely)

Add to `litellm/config-litellm.yaml` → `router_settings`:

```yaml
router_settings:
  routing_strategy: latency-based-routing
  enable_pre_call_checks: true     # NEW — filter deployments by max_input_tokens before routing
  num_retries: 3
  # ... rest unchanged
```

**Mechanism** (verified against LiteLLM `router.py` source): with `enable_pre_call_checks: true`, LiteLLM runs `_pre_call_checks` BEFORE the routing strategy. It calls `litellm.token_counter(messages=messages)` and filters out any deployment where `input_tokens > max_input_tokens` (read from `model_info`, merged over the cost map). The routing strategy then picks from the **survivors** only. For the 186K-token request, all 128K deployments are filtered out and latency-based routing picks the cheapest 262K/1M survivor.

**Known limitation (accepted):** the pre-call check counts INPUT tokens only — it does NOT add `max_tokens` (output budget). So a request with 120K input + 32K output against a 128K model passes pre-call (120 < 128) but 400s at the provider (120+32=152 > 128). For THIS issue, input alone (153 496) exceeds 128K, so the pre-call check correctly filters the 128K models. The input+output accounting gap is an upstream LiteLLM limitation (RFC #28769, unimplemented in v1.92.0) — out of scope to fix here.

### Layer 2 — `max_input_tokens` on every deployment (makes the check accurate)

Add `max_input_tokens` to the `model_info` of every deployment that lacks it. Current state (from `config-litellm.yaml`):

| Group | Deployment | Has `max_input_tokens`? | Action |
|---|---|---|---|
| `m3llm` | poolside/laguna-m.1:free | ❌ | Add `max_input_tokens: 128000` (OpenRouter free tier cap) |
| `m3llm` | nvidia/nemotron-3-super-120b:free | ❌ | Add `max_input_tokens: 128000` |
| `m3llm` | inclusionai/ring-2.6-1t | ❌ | Add `max_input_tokens: 262144` |
| `m3llm` | @cf/zai-org/glm-5.2 | ❌ | Add `max_input_tokens: 262144` |
| `m3llm` | mistral/mistral-large-latest | ❌ | Add `max_input_tokens: 128000` |
| `m3llm` | nvidia/nemotron-3-ultra-550b:free | ❌ | Add `max_input_tokens: 1000000` |
| `m3llm` | inclusionai/ling-2.6-flash | ❌ | Add `max_input_tokens: 262144` |
| `m3llm` | qwen3.7-plus | ✅ `1000000` | No change |
| `m3llm` | qwen3.6-35b-a3b | ✅ `262144` | No change |
| `m3llm-reasoning` | deepseek-v4-flash | ❌ | **Add `max_input_tokens: 128000`** (critical — this is where the cascade 400s) |
| `m3llm-reasoning` | gpt-oss-120b | ❌ | **Add `max_input_tokens: 128000`** (critical) |
| `m3llm-vision` | nemotron-nano-12b-vl:free | ✅ `128000` | No change |
| `m3llm-vision` | kimi-k2.6 | ✅ `262144` | No change |
| `m3llm-vision` | kimi-k2.7-code | ❌ | Add `max_input_tokens: 262144` |
| `m3llm-vision` | mistral-small-3.2 | ✅ `128000` | No change |
| `m3llm-vision` | qwen3.7-plus | ✅ `1000000` | No change |
| `m3llm-vision` | qwen3.6-35b-a3b | ✅ `262144` | No change |

Values sourced from each provider's documented context window. The `m3llm-reasoning` additions are the highest priority — without them, the pre-call check can't filter that group and the cascade 400s there first.

### Layer 3 — `context_window_fallbacks` (routes oversized requests to capable groups)

Add to `litellm/config-litellm.yaml` → `litellm_settings`:

```yaml
litellm_settings:
  drop_params: true
  max_end_user_budget_id: free
  callbacks: ["custom_callbacks.m3llm_handler"]
  # NEW — fires ONLY on ContextWindowExceededError (pre-call or provider 400).
  # Routes oversized requests directly to m3llm-vision (has 262K/1M members),
  # skipping m3llm-reasoning (128K only) which can never serve them.
  context_window_fallbacks:
    - m3llm: ["m3llm-vision"]
    - m3llm-reasoning: ["m3llm-vision"]
```

**Mechanism:** `context_window_fallbacks` fires only on `ContextWindowExceededError` (raised by the pre-call check when all deployments are filtered, or mapped from the provider 400). It is evaluated BEFORE the generic `fallbacks` list. This means:
- A large request to `m3llm` that overflows all `m3llm` deployments → `context_window_fallbacks` sends it straight to `m3llm-vision` (262K/1M), NOT to `m3llm-reasoning` (128K).
- A large request to `m3llm-reasoning` → straight to `m3llm-vision`.
- The existing `fallbacks` (`m3llm: ["m3llm-reasoning", "m3llm-vision"]`) still handle non-context errors (rate limit, access denied, 500) — both lists coexist, `context_window_fallbacks` first.

**Why `m3llm-vision` as the context-overflow target:** it's the only group with >128K members (kimi 262K, qwen 1M). Routing text-only oversized requests there is acceptable — the vision models handle text fine, and the request has nowhere else to go. The alternative (a dedicated `m3llm-long` group) is a bigger change and out of scope.

### Layer 4 — Error-handler pattern gap (friendly message when all models exhausted)

Update `plugins/functions/error_handler/error_handler.py`:

1. Add a `CONTEXT_LENGTH_PATTERNS` list matching the OpenRouter phrasing:
   ```python
   CONTEXT_LENGTH_PATTERNS = [
       r"maximum context length",
       r"context length is \d+ tokens",
       r"requested about \d+ tokens",
       r"reduce the length of either one",
       r"context.compression plugin",
   ]
   ```
2. Add a friendly bilingual `CONTEXT_LENGTH_MESSAGE` (consistent with existing bilingual style):
   ```python
   CONTEXT_LENGTH_MESSAGE = (
       "Désolé, ce que vous m'avez envoyé est trop long pour ma mémoire. "
       "Résumez ou raccourcissez votre message, ou commencez une nouvelle conversation.\n\n"
       "سَمْحْنِي، الْكَلَام لِي بَعَثْتِه طَوِيل بَرْشَا عَلَى ذَاكِرَتِي. "
       "لَخِّصْ أَوْ قَصِّر رِسَالَتِك، وِلَّا بْدَا مُحَادَثَة جْدِيدَة."
   )
   ```
3. Add `_is_context_length_error(text)` and wire it into `_format_error_message`, `stream`, and `outlet` so the context-length error class is detected and rewritten before the raw 400 reaches the user. This covers the case where all fallbacks are exhausted and the exception surfaces.

### Alternatives considered

| Alternative | Verdict |
|---|---|
| **1. Pre-call checks + context_window_fallbacks + max_input_tokens** (chosen) | ✅ Fixes the root cause: oversized requests route to capable models pre-call; no wasted 400 round-trips; friendly message if truly unservable. Minimal config change, no new code paths in LiteLLM. |
| 2. Only update error_handler patterns | ❌ Treats the symptom, not the cause. The request still fails — the user just sees a nicer message. Doesn't fix the cascade wasting 3+ failed round-trips. |
| 3. Add a dedicated `m3llm-long` group with only >128K models | ❌ Bigger structural change; `m3llm-vision` already has the capable models. Can be revisited if vision-group routing causes issues (e.g. cost, quality). |
| 4. Reduce `default_litellm_params.max_tokens` to shrink the output budget | ❌ Wrong dimension — the overflow is INPUT (153K), not output (32K). Lowering max_tokens would re-introduce the mid-sentence truncation bug (commits e3b1379→9ac2deb→0c9f49f raised it deliberately). |
| 5. Prompt/context compression plugin (OpenRouter's suggestion) | ❌ Bigger feature, not a bug fix. Out of scope; can be a future enhancement. |
| 6. Fix the "Model access denied" primary failure | ❌ Out of scope — separate upstream issue (OpenRouter key/free-tier). This spec makes the cascade survivable regardless of why the primary group failed. |

---

## Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Pre-call check tokenizer inaccuracy** — LiteLLM's `token_counter` can be off 5-15% for non-OpenAI tokenizers, causing false positives (routing a fittable request to a bigger model) or false negatives (still 400ing). | Medium | Low (false positives just use a bigger model; false negatives fall through to `context_window_fallbacks` then friendly error) | Acceptable — the fallback chain is the safety net. Add a comment in the config documenting the known limitation. |
| **`max_input_tokens` values wrong** — if a provider's documented context window is smaller than what we set, the pre-call check lets through a request that 400s anyway. | Low | Low (falls through to `context_window_fallbacks` → friendly error) | Use conservative values from official docs; the regression test asserts presence, not exact values. |
| **`context_window_fallbacks` to `m3llm-vision` routes text-only traffic to vision models** — vision models may be slower/costlier or behave differently for pure-text. | Medium | Low (vision models handle text fine; cost is $0 for kimi free tier, small for qwen) | Monitor via the existing `custom_callbacks` structured logs (`actual_model`, `provider`). If quality regresses, add a dedicated `m3llm-long` text-only group in a follow-up. |
| **Pre-call check adds latency** — `token_counter` runs on every request before routing. | Low | Low (tokenization is fast, ~ms; the 600s timeout dwarfs it) | Acceptable; the check prevents far more latency from failed 400 round-trips. |
| **Error-handler pattern changes miss a variant** — OpenRouter may phrase the error differently in the future. | Low | Low (the raw error is still logged for ops; only the user-facing message is at risk of not being rewritten) | Add all 5 pattern variants; the `BAD_REQUEST_PATTERNS` (`BadRequestError`) is the catch-all backstop. |
| **Config change requires LiteLLM restart** — `config-litellm.yaml` is volume-mounted, so `docker compose up -d --no-deps --force-recreate litellm` suffices (no image rebuild). | None | None | Deploy via `scripts/deploy_litellm.sh` flow (or just recreate the container since config is volume-mounted). |

---

## Validation

### Unit / config tests (in `litellm/tests/`)

1. **`test_config_pre_call_checks.py`** (new) — assert `router_settings.enable_pre_call_checks == true`.
2. **`test_config_max_input_tokens.py`** (new) — assert every deployment in `model_list` has `max_input_tokens` in `model_info` (no deployment missing it). Parameterize over all deployments.
3. **`test_config_context_window_fallbacks.py`** (new) — assert `litellm_settings.context_window_fallbacks` exists, has entries for `m3llm` and `m3llm-reasoning`, and each fallback list contains `m3llm-vision`.
4. **`test_custom_callbacks.py`** (extend) — add a test that the OpenRouter context-length error body ("maximum context length is 128000 tokens...") is classified as a context-length error and rewritten to the bilingual message. Test both the `RateLimitMiddleware` path (JSON body) and the pattern-matching functions.
5. **`error_handler` unit tests** (extend `plugins/functions/error_handler/test_*.py`) — add a test that the OpenRouter context-length phrasing matches `_is_context_length_error` and that `outlet`/`stream` rewrite it to `CONTEXT_LENGTH_MESSAGE`.

### Manual validation (local, before deploy)

```bash
# 1. Config loads without YAML errors
python -c "import yaml; yaml.safe_load(open('litellm/config-litellm.yaml'))"

# 2. All LiteLLM tests pass
pytest litellm/tests/ -v

# 3. error_handler tests pass
pytest plugins/functions/error_handler/ -v
```

### E2E browser test (after deploy, per AGENTS.md)

**Deploy flow:** changes touch `litellm/config-litellm.yaml` + `plugins/functions/error_handler/error_handler.py` → triggers `deploy-litellm.yml` (~10-20 min) + `sync_plugins.yml` (~5 min). Wait per the AGENTS.md table before polling.

**Test cases (minimum 2):**

| # | Query | Expected behavior |
|---|---|---|
| 1 (happy path) | A normal short query ("Salut, ça va ?") | Model responds normally — pre-call checks don't break small requests. |
| 2 (oversized request — the bug) | A very long conversation or a huge pasted document (>128K tokens) that previously triggered the cascade | Either (a) the request succeeds on a 262K/1M model (kimi/qwen) — pre-call routing worked, OR (b) if truly unservable, the user sees the friendly bilingual `CONTEXT_LENGTH_MESSAGE` — NOT the raw OpenRouter 400. Screenshot the result. |

**Verification steps:**
1. Open `https://m3llm.cafe/`, type into `#chat-input`, submit via `button[type="submit"]`.
2. Wait 10-20s, `browser_snapshot` — check for "Exploring <tool>" or a direct answer.
3. For the oversized case: confirm NO raw "OpenrouterException" / "maximum context length is 128000 tokens" text appears in the snapshot. Confirm the bilingual friendly message appears instead.
4. `browser_screenshot` for regression evidence.

### Success criteria
- [ ] `pytest litellm/tests/` passes (including new tests).
- [ ] `pytest plugins/functions/error_handler/` passes.
- [ ] Normal short queries still work end-to-end on m3llm.cafe (no regression from pre-call checks).
- [ ] An oversized request either succeeds on a large-context model OR shows the friendly bilingual message — never the raw OpenRouter 400.
- [ ] LiteLLM structured logs (`custom_callbacks`) show `actual_model` as a 262K/1M model for oversized requests (not a 128K model that 400s).

---

## Implementation order (suggested)

1. **Config changes** (`litellm/config-litellm.yaml`): add `enable_pre_call_checks`, `max_input_tokens` on all deployments, `context_window_fallbacks`. Single commit.
2. **Error-handler changes** (`plugins/functions/error_handler/error_handler.py`): add `CONTEXT_LENGTH_PATTERNS`, `CONTEXT_LENGTH_MESSAGE`, `_is_context_length_error`, wire into `stream`/`outlet`. Single commit.
3. **Tests** (`litellm/tests/test_config_*.py`, `litellm/tests/test_custom_callbacks.py`, `plugins/functions/error_handler/test_*.py`): add the new assertions. Single commit.
4. **Run tests locally** — `pytest litellm/tests/ plugins/functions/error_handler/ -v`.
5. **Commit + push** — triggers `deploy-litellm.yml` + `sync_plugins.yml`.
6. **Wait for deploy**, then run the E2E browser test above.

> **Note:** The config + error-handler changes can be in one PR (they're tightly coupled — the config prevents the cascade, the error-handler handles the exhaustion case). Tests should be in the same PR so the regression guards ship together.