"""Regression test for the cascading context-window fallback bug (#196).

Root cause: when a request exceeded the context window of every deployment
in the `m3llm` group (~186K tokens vs a mix of 128K/262K/1M ctx windows):

1. `enable_pre_call_checks` was NOT set in `router_settings`, so the router
   sent the oversized request to every deployment blindly instead of
   filtering out the too-small ones before the call.
2. Most `m3llm` group deployments lacked `max_input_tokens` in `model_info`,
   so even with pre-call checks the router could not filter — it did not know
   the deployment context windows.
3. `context_window_fallbacks` was NOT configured. The config comment at the
   time even referenced it ("context_window_fallbacks only fires on
   token-overflow") but the setting was never actually set. So the oversized
   request fell through to the catch-all `fallbacks` chain, which retried the
   SAME oversized request on `m3llm-reasoning` then `m3llm-vision` — both
   also failed with the same OpenRouter 400 BadRequest.
4. OpenRouter's error text says "endpoint's maximum context length" which
   LiteLLM does NOT map to `ContextWindowExceededError` (it only maps
   "model's maximum context length", see
   `litellm_core_utils/exception_mapping_utils.py`). So even if
   `context_window_fallbacks` had been set, it would not have fired on the
   raw provider error. The fix is `enable_pre_call_checks: true`, which
   raises a SYNTHETIC `ContextWindowExceededError` before the call — that
   synthetic error DOES trigger `context_window_fallbacks`.

Fix (three parts, all asserted below):
  - `max_input_tokens` (+ `max_output_tokens`) on every deployment.
  - `enable_pre_call_checks: true` in `router_settings`.
  - `context_window_fallbacks` in `litellm_settings` routing
    `m3llm` -> `m3llm-reasoning` -> `m3llm-vision` (each has at least one
    1M-context deployment). `m3llm-vision` is intentionally NOT given a
    context_window_fallbacks entry: there is no larger vision-capable group,
    and falling back to a text-only group would silently drop vision.

Evidence:
  - Production chat https://m3llm.cafe/c/38895883-7829-4b8a-aaba-782908973721
  - LiteLLM reliability docs: https://docs.litellm.ai/docs/proxy/reliability
  - LiteLLM routing / pre-call checks: https://docs.litellm.ai/docs/routing
"""
import pytest
import yaml
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config-litellm.yaml"

# Groups that must have a context_window_fallbacks entry. m3llm-vision is
# excluded on purpose (see module docstring).
GROUPS_NEEDING_CTX_FALLBACK = {"m3llm", "m3llm-reasoning"}
# Groups that must NOT have one (would silently drop vision capability).
GROUPS_WITHOUT_CTX_FALLBACK = {"m3llm-vision"}

# Chat-completion groups that participate in context-window routing. Non-chat
# groups (image generation `kharbech`, embeddings `namoos`) are excluded: the
# pre-call token counter operates on chat `messages`, and these deployments
# use different request shapes (image prompt / embedding input) that do not
# flow through the context_window_fallbacks chain.
CHAT_GROUPS = {"m3llm", "m3llm-reasoning", "m3llm-vision"}


def _is_chat_deployment(deployment):
    """True if this deployment participates in chat-completion routing
    (the path enable_pre_call_checks filters on). Embedding and image-gen
    deployments are excluded.
    """
    if deployment.get("model_name") in CHAT_GROUPS:
        return True
    # Embedding deployments declare mode: embedding.
    if deployment.get("model_info", {}).get("mode") == "embedding":
        return False
    # Image-gen deployments (FLUX etc.) are not chat completions.
    model = deployment.get("litellm_params", {}).get("model", "")
    if "flux" in model.lower():
        return False
    return deployment.get("model_name") in CHAT_GROUPS


@pytest.fixture
def config():
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def _deployments_by_group(config):
    """Return {model_name: [deployment_dict, ...]} for model_list."""
    groups = {}
    for deployment in config.get("model_list", []):
        name = deployment.get("model_name")
        if name:
            groups.setdefault(name, []).append(deployment)
    return groups


def test_enable_pre_call_checks_is_true(config):
    """Without `enable_pre_call_checks: true`, the router sends oversized
    requests to providers regardless of token count — reproducing #196.
    The setting must be present and truthy in router_settings.
    """
    router_settings = config.get("router_settings", {})
    assert router_settings.get("enable_pre_call_checks") is True, (
        "router_settings.enable_pre_call_checks must be true. Without it the "
        "router does not filter deployments by context window before the call, "
        "so oversized requests hit the provider, get a 400 BadRequest that "
        "LiteLLM does NOT map to ContextWindowExceededError, and cascade "
        "through the catch-all `fallbacks` chain — reproducing #196."
    )


def test_context_window_fallbacks_configured(config):
    """`context_window_fallbacks` must be set in litellm_settings (preferred
    location per the config_settings reference) and must cover every group
    that has a larger group to fall back to.
    """
    litellm_settings = config.get("litellm_settings", {})
    assert "context_window_fallbacks" in litellm_settings, (
        "litellm_settings.context_window_fallbacks is missing. Without it, "
        "when enable_pre_call_checks filters out all deployments in a group, "
        "the synthetic ContextWindowExceededError has nowhere to route and "
        "the user sees a raw error — reproducing #196."
    )
    cw_fallbacks = litellm_settings["context_window_fallbacks"]
    assert isinstance(cw_fallbacks, list), (
        f"context_window_fallbacks must be a list of dicts, got {type(cw_fallbacks)}"
    )

    # Build {source_group: [target_groups]} from the list-of-dicts shape.
    fallback_map = {}
    for entry in cw_fallbacks:
        assert isinstance(entry, dict) and len(entry) == 1, (
            f"each context_window_fallbacks entry must be a single-key dict, "
            f"got {entry!r}"
        )
        src, targets = next(iter(entry.items()))
        assert isinstance(targets, list), (
            f"context_window_fallbacks targets must be a list, got {targets!r}"
        )
        fallback_map[src] = targets

    for group in GROUPS_NEEDING_CTX_FALLBACK:
        assert group in fallback_map, (
            f"context_window_fallbacks has no entry for {group!r}. When all "
            f"deployments in {group!r} are too small for a request, the router "
            f"needs a larger-window group to fall back to."
        )

    for group in GROUPS_WITHOUT_CTX_FALLBACK:
        assert group not in fallback_map, (
            f"{group!r} must NOT have a context_window_fallbacks entry: there "
            f"is no larger vision-capable group, and falling back to a "
            f"text-only group would silently drop vision capability."
        )


def test_context_window_fallbacks_targets_exist(config):
    """Every target group named in context_window_fallbacks must be a real
    model_name in model_list — otherwise the fallback chain dead-ends.
    """
    litellm_settings = config.get("litellm_settings", {})
    cw_fallbacks = litellm_settings.get("context_window_fallbacks", [])
    known_groups = {d.get("model_name") for d in config.get("model_list", [])}

    for entry in cw_fallbacks:
        src, targets = next(iter(entry.items()))
        for tgt in targets:
            assert tgt in known_groups, (
                f"context_window_fallbacks references unknown group {tgt!r} "
                f"(target of {src!r}). It must be a model_name defined in "
                f"model_list."
            )


def test_every_deployment_has_max_input_tokens(config):
    """Every CHAT deployment in model_list must declare `max_input_tokens`
    in `model_info`. Without it, enable_pre_call_checks cannot filter the
    deployment by context window — it is treated as unlimited and the check
    is skipped for it, so an oversized request can still slip through.

    Non-chat deployments (image-gen `kharbech`, embeddings `namoos`) are
    excluded: the pre-call token counter operates on chat `messages`, and
    those deployments use different request shapes that do not flow through
    the context_window_fallbacks chain.
    """
    missing = []
    for deployment in config.get("model_list", []):
        if not _is_chat_deployment(deployment):
            continue
        model_id = deployment.get("litellm_params", {}).get("model", "?")
        model_info = deployment.get("model_info", {})
        if "max_input_tokens" not in model_info:
            missing.append(model_id)

    assert not missing, (
        "These chat deployments are missing model_info.max_input_tokens, "
        "which enable_pre_call_checks needs to filter by context window: "
        f"{missing}. Without it the router treats them as unlimited and "
        "oversized requests slip through — reproducing #196."
    )


def test_every_deployment_has_max_output_tokens(config):
    """Every CHAT deployment must also declare `max_output_tokens` so the
    router can compute the total context budget (input + output) correctly.
    This is a companion to max_input_tokens added in the same fix. Non-chat
    deployments are excluded (see test_every_deployment_has_max_input_tokens).
    """
    missing = []
    for deployment in config.get("model_list", []):
        if not _is_chat_deployment(deployment):
            continue
        model_id = deployment.get("litellm_params", {}).get("model", "?")
        model_info = deployment.get("model_info", {})
        if "max_output_tokens" not in model_info:
            missing.append(model_id)

    assert not missing, (
        "These chat deployments are missing model_info.max_output_tokens: "
        f"{missing}. It is the companion to max_input_tokens and lets the "
        "router compute the full context budget."
    )


def test_max_input_tokens_are_positive_ints(config):
    """max_input_tokens must be a positive integer — a string or zero would
    silently disable the pre-call filter for that deployment. Only chat
    deployments are checked (non-chat deployments are excluded).
    """
    bad = []
    for deployment in config.get("model_list", []):
        if not _is_chat_deployment(deployment):
            continue
        model_id = deployment.get("litellm_params", {}).get("model", "?")
        val = deployment.get("model_info", {}).get("max_input_tokens")
        if not isinstance(val, int) or val <= 0:
            bad.append((model_id, val))

    assert not bad, (
        "max_input_tokens must be a positive int. Non-int or non-positive "
        f"values silently disable the pre-call filter: {bad}"
    )


def test_each_fallback_group_has_at_least_one_large_window_deployment(config):
    """The whole point of context_window_fallbacks is to route to a group
    that CAN fit the oversized request. Every target group must have at
    least one deployment with a large context window (>= 262144, the size
    of the production request that triggered #196 was ~186K input). If a
    target group only has 128K deployments, the fallback chain just
    re-fails there.
    """
    groups = _deployments_by_group(config)
    litellm_settings = config.get("litellm_settings", {})
    cw_fallbacks = litellm_settings.get("context_window_fallbacks", [])
    # 262144 = 256K. The #196 request was ~186K input; a 262K window fits it.
    MIN_USEFUL_WINDOW = 262144

    for entry in cw_fallbacks:
        src, targets = next(iter(entry.items()))
        for tgt in targets:
            deployments = groups.get(tgt, [])
            max_window = max(
                (d.get("model_info", {}).get("max_input_tokens", 0) for d in deployments),
                default=0,
            )
            assert max_window >= MIN_USEFUL_WINDOW, (
                f"context_window_fallbacks target {tgt!r} (fallback of {src!r}) "
                f"has no deployment with max_input_tokens >= {MIN_USEFUL_WINDOW}. "
                f"Largest in {tgt!r} is {max_window}. The fallback chain would "
                f"just re-fail there on the same oversized request."
            )


def test_m3llm_group_has_at_least_one_large_window_deployment(config):
    """The m3llm group itself must keep at least one large-window deployment
    so that normal (non-oversized) requests that happen to be long still
    have an in-group option before falling back. This guards against
    accidentally removing all the 262K/1M deployments from m3llm.
    """
    groups = _deployments_by_group(config)
    m3llm_deployments = groups.get("m3llm", [])
    max_window = max(
        (d.get("model_info", {}).get("max_input_tokens", 0) for d in m3llm_deployments),
        default=0,
    )
    assert max_window >= 262144, (
        f"m3llm group has no deployment with max_input_tokens >= 262144 "
        f"(largest is {max_window}). Keep at least one 262K/1M deployment in "
        f"the primary group so long-but-legal requests do not need to fall back."
    )