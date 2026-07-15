"""Regression test for the mid-sentence truncation bug.

Root cause: `litellm_settings.max_tokens: 4096` capped requests via an
undocumented `setattr(litellm, "max_tokens", 4096)` path. For reasoning
models (Nemotron, GLM 5.2, Hy3, DeepSeek V4 Flash), `max_tokens` counts
hidden reasoning tokens + visible output together. A model that reasons for
3500 tokens has only ~596 left for the answer -> the response truncates
mid-sentence with `finish_reason="length"` (or, when reasoning consumes the
entire budget, returns reasoning-only with no message block and `done=True`).

Fix: move the cap to the documented `router_settings.default_litellm_params
.max_tokens` with a reasoning-safe value (16384). Per-model
`litellm_params.max_tokens` (if added later) overrides this default.

Evidence:
- https://github.com/BerriAI/litellm/issues/8835 (proxy injects max_tokens default)
- https://docs.litellm.ai/docs/completion/input (max_completion_tokens includes reasoning)
- https://docs.litellm.ai/docs/proxy/config_settings (default_litellm_params is documented)
- Shared chats cfb4bfa8 (jardinage) + e14b705e (conte tunisien) on m3llm.cafe
"""
import pytest
import yaml
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config-litellm.yaml"


@pytest.fixture
def config():
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def test_no_undocumented_litellm_settings_max_tokens(config):
    """`litellm_settings.max_tokens` relies on an undocumented setattr path
    and is NOT in the official litellm_settings reference table. It must not
    be used to cap output tokens. This test fails if it reappears.
    """
    litellm_settings = config.get("litellm_settings", {})
    assert "max_tokens" not in litellm_settings, (
        "litellm_settings.max_tokens is an undocumented setattr path that "
        "caused mid-sentence truncation on reasoning models. Use "
        "router_settings.default_litellm_params.max_tokens instead. "
        f"Found: litellm_settings.max_tokens={litellm_settings.get('max_tokens')}"
    )


def test_router_default_max_tokens_is_reasoning_safe(config):
    """The documented global default must be high enough for reasoning models
    where the budget includes hidden reasoning tokens. 4096 was insufficient
    (commit e3b1379 raised 2048->4096 but truncation persisted). 16384 gives
    a reasoning model room to think and still produce a full answer.
    """
    router_settings = config.get("router_settings", {})
    default_params = router_settings.get("default_litellm_params", {})
    assert "max_tokens" in default_params, (
        "router_settings.default_litellm_params.max_tokens is the documented "
        "global default and must be set (was previously the buggy "
        "litellm_settings.max_tokens)."
    )
    max_tokens = default_params["max_tokens"]
    assert max_tokens >= 16384, (
        f"max_tokens={max_tokens} is too low for reasoning models (reasoning + "
        "output share the same budget). Must be >= 16384. The previous 4096 "
        "cap caused mid-sentence truncation on m3llm.cafe."
    )


def test_per_model_max_tokens_overrides_default_if_set(config):
    """If any per-model litellm_params.max_tokens is set, it must be >= the
    global default for reasoning models (so a reasoning model is never forced
    below the safe floor). This is a guard against accidentally re-tightening
    a reasoning deployment back to 4096.
    """
    reasoning_model_substrings = (
        "nemotron", "hy3", "glm-5", "gpt-oss", "deepseek-v4", "ring-2.6",
    )
    default_params = config.get("router_settings", {}).get("default_litellm_params", {})
    global_floor = default_params.get("max_tokens", 16384)

    for deployment in config.get("model_list", []):
        litellm_params = deployment.get("litellm_params", {})
        model_id = litellm_params.get("model", "")
        per_model_max = litellm_params.get("max_tokens")
        if per_model_max is None:
            continue  # inherits the global default — fine
        is_reasoning = any(s in model_id.lower() for s in reasoning_model_substrings)
        if is_reasoning:
            assert per_model_max >= global_floor, (
                f"Per-model max_tokens={per_model_max} for reasoning model "
                f"{model_id!r} is below the safe floor {global_floor}. "
                "Reasoning models need a large budget (reasoning + output share it)."
            )