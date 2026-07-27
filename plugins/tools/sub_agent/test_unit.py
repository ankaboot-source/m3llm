"""
Unit tests for the sub_agent tool — concision & anti-fan-out regression (issue #218).

These tests guard the system-prompt and docstring changes that make m3llm:
  - answer concisely at conversation start instead of overthinking,
  - stop spawning one sub-agent per discipline for broad requests,
  - prefer shorter answers; details emerge from conversation, not answer length.

They are pure-static (no network, no OpenWebUI runtime): they load the prompt
file and the plugin module from disk and assert on text content.
"""

import importlib.util
import os
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PROMPT_PATH = REPO_ROOT / "config" / "SYSTEM_PROMPT.md"
PLUGIN_PATH = REPO_ROOT / "plugins" / "tools" / "sub_agent" / "sub_agent.py"


# --------------------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------------------

@pytest.fixture
def prompt_text() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


@pytest.fixture
def sub_agent_module():
    """Load plugins/tools/sub_agent/sub_agent.py as a module (no __init__.py)."""
    spec = importlib.util.spec_from_file_location("sub_agent_under_test", PLUGIN_PATH)
    assert spec is not None and spec.loader is not None, (
        "importlib could not build a spec/loader for sub_agent.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def tools_class(sub_agent_module):
    return sub_agent_module.Tools


# --------------------------------------------------------------------------------------
# System prompt — concision & rythme section
# --------------------------------------------------------------------------------------

class TestSystemPromptConcision:
    """TC-CONCISE-001..004 — the prompt must teach concision, not verbosity."""

    def test_has_concision_section(self, prompt_text):
        # TC-CONCISE-001: a dedicated CONCISION & RYTHME section exists.
        assert "CONCISION" in prompt_text.upper(), (
            "SYSTEM_PROMPT.md must contain a CONCISION section (issue #218)"
        )

    def test_concise_at_conversation_start(self, prompt_text):
        # TC-CONCISE-002: prompt tells the model to be brief at the start of
        # a conversation and let details emerge from follow-ups.
        lowered = prompt_text.lower()
        assert "début" in lowered or "start" in lowered or "premier" in lowered, (
            "Concision rule must mention conversation start"
        )
        assert "court" in lowered or "bref" in lowered or "concis" in lowered, (
            "Concision rule must tell the model to be brief/short"
        )

    def test_warns_against_sub_agent_fan_out(self, prompt_text):
        # TC-CONCISE-003: prompt warns against spawning one sub-agent per
        # discipline for broad requests. Assert the anti-pattern phrase is
        # present AND negated — not just that the word "matière" exists.
        lowered = prompt_text.lower()
        assert "sub_agent" in lowered or "sub-agent" in lowered, (
            "Prompt must mention sub_agent in the concision/anti-fan-out rule"
        )
        # The anti-pattern must be named and negated: "par matière" / "par
        # discipline" co-occurring with a negation token ("pas" / "ne ").
        assert (
            ("par matière" in lowered or "par discipline" in lowered)
            and ("pas" in lowered or "ne " in lowered or "jamais" in lowered)
        ), "Prompt must name and negate the one-agent-per-discipline anti-pattern"

    def test_prompt_length_bounded(self, prompt_text):
        # TC-CONCISE-004: the prompt stays under 120 lines so concision rules
        # do not bloat the model's context.
        line_count = prompt_text.count("\n") + 1
        assert line_count <= 120, (
            f"SYSTEM_PROMPT.md is {line_count} lines; keep it ≤120 to honor concision"
        )


# --------------------------------------------------------------------------------------
# sub_agent.run_sub_agent docstring — no MANDATORY delegation
# --------------------------------------------------------------------------------------

class TestRunSubAgentDocstring:
    """TC-CONCISE-005..006 — soften the MANDATORY delegation language."""

    def test_removes_mandatory_delegation(self, tools_class):
        # TC-CONCISE-005: the run_sub_agent docstring must NOT contain the
        # old MANDATORY/"you MUST NOT"/"When in doubt, delegate" language.
        doc = tools_class.run_sub_agent.__doc__ or ""
        lowered = doc.lower()
        assert "mandatory" not in lowered, (
            "run_sub_agent docstring must drop 'MANDATORY' (issue #218 root cause)"
        )
        assert "you must not" not in lowered, (
            "run_sub_agent docstring must drop 'you MUST NOT perform it yourself'"
        )
        assert "when in doubt, delegate" not in lowered, (
            "run_sub_agent docstring must drop 'When in doubt, delegate'"
        )

    def test_delegation_is_optional(self, tools_class):
        # TC-CONCISE-006: delegation is framed as optional, reserved for
        # genuinely long tool-heavy tasks — not as the default for anything
        # that looks like 3+ steps. Require a reservation/optional signal,
        # not just the generic word "long" which appears in many contexts.
        doc = tools_class.run_sub_agent.__doc__ or ""
        lowered = doc.lower()
        assert (
            "option" in lowered
            or "reserve" in lowered
            or "only when" in lowered
            or "otherwise" in lowered
        ), (
            "run_sub_agent docstring must frame delegation as optional / reserved "
            "for long tool-heavy tasks, not the default"
        )

    def test_preserves_positive_delegation_criterion(self, tools_class):
        # TC-CONCISE-006b: guard against over-correction — the docstring must
        # STILL tell the model to delegate genuinely long tool-heavy tasks.
        # If a future edit removes the positive criterion, this fails.
        doc = tools_class.run_sub_agent.__doc__ or ""
        lowered = doc.lower()
        assert (
            ("long" in lowered or "deep" in lowered)
            and ("tool" in lowered or "outil" in lowered)
        ), (
            "run_sub_agent docstring must keep a positive criterion for "
            "delegating genuinely long tool-heavy tasks (anti over-correction)"
        )


# --------------------------------------------------------------------------------------
# sub_agent.run_parallel_sub_agents docstring — no one-agent-per-discipline
# --------------------------------------------------------------------------------------

class TestRunParallelSubAgentsDocstring:
    """TC-CONCISE-007 — warn against one-agent-per-discipline fan-out."""

    def test_warns_against_per_discipline_fan_out(self, tools_class):
        # TC-CONCISE-007: the run_parallel_sub_agents docstring must warn
        # against spawning one agent per matière/discipline for a broad
        # request that could be answered directly.
        doc = tools_class.run_parallel_sub_agents.__doc__ or ""
        lowered = doc.lower()
        assert (
            "matière" in lowered
            or "discipline" in lowered
            or "per subject" in lowered
            or "fan-out" in lowered
            or "fan out" in lowered
            or "one agent per" in lowered
            or "un agent par" in lowered
        ), (
            "run_parallel_sub_agents docstring must warn against "
            "one-agent-per-discipline fan-out"
        )


# --------------------------------------------------------------------------------------
# Plugin surface preserved
# --------------------------------------------------------------------------------------

class TestPluginSurface:
    """TC-CONCISE-008 — both async methods still exist and are callable."""

    def test_tools_class_exposes_both_methods(self, tools_class):
        # TC-CONCISE-008: the Tools class still exposes run_sub_agent and
        # run_parallel_sub_agents as async methods.
        import inspect

        assert hasattr(tools_class, "run_sub_agent"), "run_sub_agent must exist"
        assert hasattr(tools_class, "run_parallel_sub_agents"), (
            "run_parallel_sub_agents must exist"
        )
        assert inspect.iscoroutinefunction(tools_class.run_sub_agent), (
            "run_sub_agent must be async"
        )
        assert inspect.iscoroutinefunction(tools_class.run_parallel_sub_agents), (
            "run_parallel_sub_agents must be async"
        )