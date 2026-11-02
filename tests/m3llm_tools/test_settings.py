"""Contract tests for m3llm_tools.settings (env-driven Valves)."""

import pytest
from pydantic import BaseModel, Field

from m3llm_tools.exceptions import ExitCode, UsageError
from m3llm_tools.settings import apply_valves, valve_env_name


class FakeValves(BaseModel):
    enabled: bool = Field(default=True)
    count: int = Field(default=10)
    ratio: float = Field(default=0.5)
    name: str = Field(default="x")
    tags: list = Field(default_factory=list)


def test_valve_env_name():
    assert valve_env_name("career_tunisia", "scrape_enabled") == (
        "M3LLM_CAREER_TUNISIA_SCRAPE_ENABLED"
    )
    assert valve_env_name("scisearch", "openalex_api_key") == (
        "M3LLM_SCISEARCH_OPENALEX_API_KEY"
    )


def test_apply_valves_no_env_is_noop():
    v = FakeValves()
    apply_valves("fake", v)
    assert v.enabled is True
    assert v.count == 10


@pytest.mark.parametrize("raw,expected", [("false", False), ("False", False), ("0", False), ("no", False), ("off", False)])
def test_apply_valves_bool_falsy(monkeypatch, raw, expected):
    monkeypatch.setenv("M3LLM_FAKE_ENABLED", raw)
    v = FakeValves()
    apply_valves("fake", v)
    assert v.enabled is expected


@pytest.mark.parametrize("raw", ["true", "1", "yes", "on", "TRUE"])
def test_apply_valves_bool_truthy(monkeypatch, raw):
    monkeypatch.setenv("M3LLM_FAKE_ENABLED", raw)
    v = FakeValves(enabled=False)
    apply_valves("fake", v)
    assert v.enabled is True


def test_apply_valves_int_float_str(monkeypatch):
    monkeypatch.setenv("M3LLM_FAKE_COUNT", "42")
    monkeypatch.setenv("M3LLM_FAKE_RATIO", "1.25")
    monkeypatch.setenv("M3LLM_FAKE_NAME", "tunis")
    v = FakeValves()
    apply_valves("fake", v)
    assert v.count == 42 and isinstance(v.count, int)
    assert v.ratio == 1.25 and isinstance(v.ratio, float)
    assert v.name == "tunis"


def test_apply_valves_list_via_json(monkeypatch):
    monkeypatch.setenv("M3LLM_FAKE_TAGS", '["a", "b"]')
    v = FakeValves()
    apply_valves("fake", v)
    assert v.tags == ["a", "b"]


def test_apply_valves_bad_int_raises_usage_error(monkeypatch):
    monkeypatch.setenv("M3LLM_FAKE_COUNT", "not-a-number")
    v = FakeValves()
    with pytest.raises(UsageError) as excinfo:
        apply_valves("fake", v)
    assert excinfo.value.exit_code is ExitCode.USAGE
    assert "M3LLM_FAKE_COUNT" in str(excinfo.value)


def test_apply_valves_bad_bool_raises_usage_error(monkeypatch):
    monkeypatch.setenv("M3LLM_FAKE_ENABLED", "maybe")
    v = FakeValves()
    with pytest.raises(UsageError):
        apply_valves("fake", v)


def test_apply_valves_bad_json_list_raises_usage_error(monkeypatch):
    monkeypatch.setenv("M3LLM_FAKE_TAGS", "[oops")
    v = FakeValves()
    with pytest.raises(UsageError):
        apply_valves("fake", v)


def test_apply_valves_non_pydantic_is_noop():
    class Plain:
        pass

    obj = Plain()
    apply_valves("fake", obj)  # must not raise


def test_apply_valves_real_scisearch_valves(monkeypatch):
    """End-to-end on a real plugin Valves class (no network involved)."""
    from plugins.tools.scisearch.scisearch import Tools

    monkeypatch.setenv("M3LLM_SCISEARCH_USE_SCIMESH", "false")
    monkeypatch.setenv("M3LLM_SCISEARCH_MAX_RESULTS", "3")
    v = Tools.Valves()
    apply_valves("scisearch", v)
    assert v.use_scimesh is False
    assert v.max_results == 3
