"""Contract tests for m3llm_tools.registry — adapters, shims, invoke mapping.

Zero network: HTTP layers are monkeypatched on the tool instance.
"""

import sys

import pytest
from fastapi.responses import HTMLResponse

from m3llm_tools.exceptions import (
    AuthError,
    ExitCode,
    NotFoundError,
    RateLimitedError,
    ToolError,
    UpstreamError,
    UsageError,
)
from m3llm_tools.registry import (
    EventEmitterShim,
    ToolResult,
    event_call_shim,
    get_adapter,
    list_tool_ids,
    load_tool_module,
    repo_root,
)

EXPECTED_COUNT = 18


# --------------------------------------------------------------------------
# module loading / ids / repo root
# --------------------------------------------------------------------------

def test_repo_root_and_syspath():
    root = repo_root()
    assert (root / "plugins" / "tools").is_dir()
    assert str(root) in sys.path


def test_list_tool_ids_sorted_no_sub_agent():
    ids = list_tool_ids()
    assert ids == sorted(ids)
    assert len(ids) == EXPECTED_COUNT
    assert "sub_agent" not in ids
    assert {"scisearch", "flashcards", "career_tunisia"} <= set(ids)


def test_load_tool_module():
    mod = load_tool_module("scisearch")
    assert hasattr(mod, "Tools")


def test_load_tool_module_unknown_raises_not_found():
    with pytest.raises(NotFoundError):
        load_tool_module("no_such_tool")


def test_get_adapter_unknown_raises_not_found():
    with pytest.raises(NotFoundError) as excinfo:
        get_adapter("no_such_tool")
    assert excinfo.value.exit_code is ExitCode.NOT_FOUND


def test_get_adapter_cached():
    assert get_adapter("scisearch") is get_adapter("scisearch")


# --------------------------------------------------------------------------
# shims
# --------------------------------------------------------------------------

async def test_event_emitter_shim_collects():
    shim = EventEmitterShim()
    await shim({"type": "status", "data": {"description": "working"}})
    await shim({"type": "status", "data": {"description": "done"}})
    assert shim.events == [
        {"type": "status", "data": {"description": "working"}},
        {"type": "status", "data": {"description": "done"}},
    ]


async def test_event_call_shim_auto_confirms():
    assert await event_call_shim({"message": "continue?"}) == {"action": True}


# --------------------------------------------------------------------------
# scisearch — describe + invoke with monkeypatched HTTP
# --------------------------------------------------------------------------

class FakeResp:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


class FakeSession:
    """Stands in for curl_cffi Session on the tool instance."""

    def __init__(self, payload, status_code=200, exc=None):
        self._payload = payload
        self._status = status_code
        self._exc = exc
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(("get", url))
        if self._exc:
            raise self._exc
        return FakeResp(self._payload, self._status)

    def head(self, url, **kwargs):
        self.calls.append(("head", url))
        if self._exc:
            raise self._exc
        return FakeResp(self._payload, self._status)


OPENALEX_WORK = {
    "doi": "10.1234/test",
    "title": "A test paper on solar energy",
    "publication_year": 2024,
    "authorships": [{"author": {"display_name": "A. Author"}}],
    "open_access": {"is_oa": True, "oa_url": "https://example.org/pdf"},
    "locations": [],
    "abstract_inverted_index": None,
}


@pytest.fixture()
def scisearch_adapter(monkeypatch):
    monkeypatch.setenv("M3LLM_SCISEARCH_USE_SCIMESH", "false")
    monkeypatch.setenv("M3LLM_SCISEARCH_MAX_RESULTS", "3")
    return get_adapter("scisearch")


def test_adapter_spec_and_valves_env(scisearch_adapter):
    assert scisearch_adapter.tool_id == "scisearch"
    assert scisearch_adapter.spec.id == "scisearch"
    assert len(scisearch_adapter.spec.methods) == 7
    inst = scisearch_adapter.instance()
    assert inst.valves.use_scimesh is False  # env valve applied
    assert inst.valves.max_results == 3
    assert scisearch_adapter.instance() is inst  # cached


def test_describe_tool_and_method(scisearch_adapter):
    tool_desc = scisearch_adapter.describe()
    assert tool_desc["tool"] == "scisearch"
    methods = tool_desc["methods"]
    assert {m["method"] for m in methods} >= {"get_bibtex", "search_papers"}

    schema = scisearch_adapter.describe("get_bibtex")
    assert schema["type"] == "object"
    assert schema["required"] == ["doi"]
    assert schema["properties"]["doi"]["type"] == "string"

    with pytest.raises(NotFoundError):
        scisearch_adapter.describe("no_such_method")


async def test_invoke_sync_style_http_path_returns_text_json(scisearch_adapter):
    """get_bibtex → get_paper → session.get (monkeypatched, zero network)."""
    fake = FakeSession(OPENALEX_WORK)
    scisearch_adapter.instance().session = fake
    result = await scisearch_adapter.invoke("get_bibtex", {"doi": "10.1234/test"})
    assert isinstance(result, ToolResult)
    assert result.kind == "text"  # bibtex/JSON string, not HTML
    assert fake.calls and fake.calls[0][0] == "get"
    assert result.meta["tool"] == "scisearch"
    assert result.meta["method"] == "get_bibtex"
    assert result.meta["status_events"] == []


async def test_invoke_json_string_parsed_stays_str_kind_text(scisearch_adapter):
    scisearch_adapter.instance().session = FakeSession(OPENALEX_WORK)
    result = await scisearch_adapter.invoke("get_paper", {"doi": "10.1234/test"})
    import json

    parsed = json.loads(result.content)
    assert parsed["title"] == "A test paper on solar energy"
    assert result.kind == "text"


async def test_invoke_dict_return_kind_json(scisearch_adapter, monkeypatch):
    async def fake_citations(doi, direction="in", max_results=None):
        return {"citations": [], "doi": doi}

    monkeypatch.setattr(
        scisearch_adapter.instance(), "get_citations", fake_citations
    )
    result = await scisearch_adapter.invoke(
        "get_citations", {"doi": "10.1234/test"}
    )
    assert result.kind == "json"
    assert result.content == {"citations": [], "doi": "10.1234/test"}


async def test_invoke_html_response_kind_ui_html(scisearch_adapter, monkeypatch):
    async def fake_html(doi):
        return HTMLResponse(content="<html><body>board</body></html>")

    monkeypatch.setattr(scisearch_adapter.instance(), "get_bibtex", fake_html)
    result = await scisearch_adapter.invoke("get_bibtex", {"doi": "x"})
    assert result.kind == "ui-html"
    assert "<html>" in result.content
    assert isinstance(result.content, str)


async def test_invoke_html_string_detected(scisearch_adapter, monkeypatch):
    async def fake_html_str(doi):
        return "  <!DOCTYPE html><html>map</html>"

    monkeypatch.setattr(scisearch_adapter.instance(), "get_bibtex", fake_html_str)
    result = await scisearch_adapter.invoke("get_bibtex", {"doi": "x"})
    assert result.kind == "ui-html"


async def test_invoke_tuple_html_plus_json(scisearch_adapter, monkeypatch):
    """chitranj-style (HTMLResponse, dict) tuple return."""

    async def fake_tuple(doi):
        return (
            HTMLResponse(content="<html>board</html>"),
            {"fen": "start", "error": False},
        )

    monkeypatch.setattr(scisearch_adapter.instance(), "get_bibtex", fake_tuple)
    result = await scisearch_adapter.invoke("get_bibtex", {"doi": "x"})
    assert result.kind == "ui-html"
    assert result.meta["json_payload"] == {"fen": "start", "error": False}


# --------------------------------------------------------------------------
# exception taxonomy through invoke
# --------------------------------------------------------------------------

def _raise_through_invoke(monkeypatch, adapter, exc, method="get_bibtex"):
    async def boom(doi):
        raise exc

    monkeypatch.setattr(adapter.instance(), method, boom)
    return adapter.invoke(method, {"doi": "x"})


async def test_invoke_import_error_maps_to_upstream(scisearch_adapter, monkeypatch):
    with pytest.raises(UpstreamError) as excinfo:
        await _raise_through_invoke(
            monkeypatch,
            scisearch_adapter,
            ImportError("No module named 'foo_dep'"),
        )
    msg = str(excinfo.value)
    assert "missing dependency" in msg
    assert "scisearch" in msg
    assert "foo_dep" in msg
    assert excinfo.value.exit_code is ExitCode.UPSTREAM


async def test_invoke_429_maps_to_rate_limited(scisearch_adapter, monkeypatch):
    with pytest.raises(RateLimitedError) as excinfo:
        await _raise_through_invoke(
            monkeypatch, scisearch_adapter, Exception("HTTP 429: Too Many Requests")
        )
    assert excinfo.value.exit_code is ExitCode.RATE_LIMITED


async def test_invoke_401_maps_to_auth(scisearch_adapter, monkeypatch):
    with pytest.raises(AuthError) as excinfo:
        await _raise_through_invoke(
            monkeypatch, scisearch_adapter, Exception("401 Unauthorized")
        )
    assert excinfo.value.exit_code is ExitCode.AUTH


async def test_invoke_403_maps_to_auth(scisearch_adapter, monkeypatch):
    with pytest.raises(AuthError):
        await _raise_through_invoke(
            monkeypatch, scisearch_adapter, Exception("403 Forbidden")
        )


async def test_invoke_network_error_maps_to_upstream(scisearch_adapter, monkeypatch):
    import httpx

    with pytest.raises(UpstreamError) as excinfo:
        await _raise_through_invoke(
            monkeypatch, scisearch_adapter, httpx.ConnectError("dns failure")
        )
    assert "dns failure" in str(excinfo.value)


async def test_invoke_unknown_exception_names_class(scisearch_adapter, monkeypatch):
    with pytest.raises(UpstreamError) as excinfo:
        await _raise_through_invoke(
            monkeypatch, scisearch_adapter, ValueError("weird things")
        )
    assert "ValueError" in str(excinfo.value)
    assert "weird things" in str(excinfo.value)


async def test_invoke_tool_error_reraised_untouched(scisearch_adapter, monkeypatch):
    original = UsageError("bad flag", offending="--doi")
    with pytest.raises(UsageError) as excinfo:
        await _raise_through_invoke(monkeypatch, scisearch_adapter, original)
    assert excinfo.value is original


async def test_invoke_unknown_method(scisearch_adapter):
    with pytest.raises(NotFoundError):
        await scisearch_adapter.invoke("no_such_method", {})


async def test_invoke_unknown_argument_is_usage_error(scisearch_adapter):
    with pytest.raises(UsageError) as excinfo:
        await scisearch_adapter.invoke("get_bibtex", {"doi": "x", "bogus": 1})
    assert "bogus" in str(excinfo.value)


# --------------------------------------------------------------------------
# flashcards — ui-html exemplar with unused __event_emitter__ param
# --------------------------------------------------------------------------

VALID_DECK = [
    {"id": "c1", "front": "2+2?", "options": ["3", "4", "5"], "correct_index": 1},
    {"id": "c2", "front": "Capitale de la Tunisie ?",
     "options": ["Sousse", "Tunis", "Sfax"], "correct_index": 1,
     "hint": "Elle est sur le golfe de Tunis."},
]


async def test_flashcards_invoke_returns_ui_html():
    adapter = get_adapter("flashcards")
    assert [m.method for m in adapter.spec.methods] == ["start_flashcards_session"]
    assert adapter.spec.methods[0].id == "flashcards"
    assert adapter.spec.methods[0].output_kind == "ui-html"
    emitter = EventEmitterShim()
    result = await adapter.invoke(
        "start_flashcards_session",
        {"deck": VALID_DECK, "title": "Maths"},
        emitter=emitter,
    )
    assert result.kind == "ui-html"
    assert isinstance(result.content, str)
    low = result.content.strip().lower()
    assert low.startswith(("<!doctype", "<html"))
    assert result.meta["status_events"] == emitter.events


async def test_flashcards_invoke_validation_error_is_text_json():
    adapter = get_adapter("flashcards")
    result = await adapter.invoke(
        "start_flashcards_session", {"deck": [{"bad": "card"}]}
    )
    # the tool returns a JSON error string so the LLM can retry
    assert result.kind == "text"
    import json

    assert "error" in json.loads(result.content)


# --------------------------------------------------------------------------
# career_tunisia — rung-3 exemplar, pure local method (no network)
# --------------------------------------------------------------------------

async def test_career_tunisia_generate_cv_pure_path():
    adapter = get_adapter("career_tunisia")
    assert adapter.spec.rung == 3
    result = await adapter.invoke(
        "generate_cv",
        {
            "user_profile": {"name": "Ahmed Ben Salah", "skills": ["python", "sql"]},
            "job_offer": {"title": "Développeur Python", "company": "Telnet",
                          "location": "Tunis"},
        },
    )
    assert result.kind == "text"
    assert "Ahmed Ben Salah" in result.content
    assert result.meta["tool"] == "career_tunisia"
    assert result.meta["method"] == "generate_cv"
    assert result.meta["status_events"] == []


async def test_career_tunisia_search_jobs_disabled_valve(monkeypatch):
    """scrape_enabled=false → the tool short-circuits with a JSON error,
    proving no network path is reached."""
    monkeypatch.setenv("M3LLM_CAREER_TUNISIA_SCRAPE_ENABLED", "false")
    adapter = get_adapter("career_tunisia")
    result = await adapter.invoke("search_jobs", {"keywords": "python"})
    import json

    assert result.kind == "text"
    assert "error" in json.loads(result.content)


# --------------------------------------------------------------------------
# assume_yes → __event_call__ shim seam
# --------------------------------------------------------------------------

async def test_event_call_injection_honors_assume_yes(scisearch_adapter, monkeypatch):
    captured = {}

    async def fake_with_call(doi, __event_call__=None):
        captured["call"] = __event_call__
        if __event_call__ is not None:
            return await __event_call__({"message": "continue?"})
        return "no-call"

    monkeypatch.setattr(scisearch_adapter.instance(), "get_bibtex", fake_with_call)
    result = await scisearch_adapter.invoke(
        "get_bibtex", {"doi": "x"}, assume_yes=True
    )
    assert result.content == {"action": True}
    result_no = await scisearch_adapter.invoke("get_bibtex", {"doi": "x"})
    assert result_no.content == {"action": False}


async def test_dunder_not_injected_when_absent(scisearch_adapter, monkeypatch):
    called_with = {}

    async def plain(doi):
        called_with["ok"] = True
        return "fine"

    monkeypatch.setattr(scisearch_adapter.instance(), "get_bibtex", plain)
    result = await scisearch_adapter.invoke("get_bibtex", {"doi": "x"})
    assert called_with["ok"] and result.content == "fine"
    assert isinstance(result, ToolResult)


def test_tool_result_defaults():
    r = ToolResult(content="hi", kind="text")
    assert r.meta == {}
    assert ToolError("x").to_dict()["exit_code"] == 5
