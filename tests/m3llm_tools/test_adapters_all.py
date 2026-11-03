"""Task 2 contract tests — ALL 18 tool adapters.

Parametrized guarantees (no network anywhere):
- ``get_adapter(tool_id)`` loads and the ToolSpec has the pinned method count;
- every MethodSpec has a non-empty description, a valid draft-07-subset
  input_schema, an ``output_kind`` in OUTPUT_KINDS and a positive timeout;
- tools declaring ``__event_emitter__`` / ``__event_call__`` / ``__user__``
  invoke through the adapter shims without TypeError (network monkeypatched);
- chitranj-style ``(HTMLResponse, dict)`` tuples surface as ui-html content
  with the JSON half in ``meta["json_payload"]``;
- openstreetmap.show_map carries the hand-written array-of-object schema.
"""

import json
import os
from pathlib import Path

import pytest

from m3llm_tools.exceptions import ExitCode, ToolError
from m3llm_tools.manifest import OUTPUT_KINDS, build_manifest
from m3llm_tools.registry import EventEmitterShim, ToolResult, get_adapter

# Pinned per-tool method counts (manifest truth, total 99 — see
# doc/migration/owui-inventory.md §1).
EXPECTED_METHOD_COUNTS = {
    "career_tunisia": 3,
    "chitranj": 12,
    "diagrams": 1,
    "docx2pdf": 2,
    "flashcards": 1,
    "football_tunisia": 13,
    "gardener": 4,
    "illustration": 1,
    "json2docx": 2,
    "openstreetmap": 15,
    "openui": 1,
    "scisearch": 7,
    "tunisian_ads": 8,
    "tunisian_devoirs": 7,
    "tunisian_islamic_tools": 5,
    "tunisian_news": 6,
    "visuals_core": 10,
    "weather": 1,
}
EXPECTED_TOTAL = 99

ALL_IDS = sorted(EXPECTED_METHOD_COUNTS)

# Env vars that would steer tools onto network/upload paths — cleared so the
# invoke tests below are deterministic and offline.
_RAW_ENV_BLOCKLIST = (
    "SUPABASE_URL",
    "SUPABASE_PUBLIC_PROJECT_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "SH_SUPABASE_PROJECT_URL",
    "SH_SUPABASE_SERVICE_ROLE_KEY",
    "TREFLE_API_KEY",
    "DEFAULT_LOCATION",
)


@pytest.fixture(autouse=True)
def _offline_env(monkeypatch):
    """Deterministic offline environment for every test in this module."""
    monkeypatch.setenv("M3LLM_SCISEARCH_USE_SCIMESH", "false")
    for var in list(os.environ):
        if var.startswith("M3LLM_") and var != "M3LLM_SCISEARCH_USE_SCIMESH":
            monkeypatch.delenv(var, raising=False)
    for var in _RAW_ENV_BLOCKLIST:
        monkeypatch.delenv(var, raising=False)


# --------------------------------------------------------------------------
# fakes
# --------------------------------------------------------------------------

class FakeResp:
    def __init__(self, payload=None, status_code=200, exc=None):
        self._payload = payload if payload is not None else {}
        self.status_code = status_code
        self._exc = exc
        self.content = b""
        self.headers = {}

    def raise_for_status(self):
        if self._exc:
            raise self._exc

    def json(self):
        return self._payload


class RaisingSession:
    """Session stub whose every verb raises — proves tools catch network
    errors themselves and never reach the wire."""

    def __init__(self, exc):
        self._exc = exc
        self.calls = []
        self.headers = {}

    def _boom(self, verb, url, *args, **kwargs):
        self.calls.append((verb, url))
        raise self._exc

    def get(self, url, *a, **k):
        return self._boom("get", url, *a, **k)

    def post(self, url, *a, **k):
        return self._boom("post", url, *a, **k)


class PayloadSession:
    """Session stub returning a canned JSON payload for every request."""

    def __init__(self, payload, status_code=200):
        self._payload = payload
        self._status = status_code
        self.calls = []
        self.headers = {}

    def get(self, url, *a, **k):
        self.calls.append(("get", url))
        return FakeResp(self._payload, self._status)

    def post(self, url, *a, **k):
        self.calls.append(("post", url))
        return FakeResp(self._payload, self._status)


class FakeChessEngine:
    """Stands in for chitranj.ChessEngine (Stockfish TCP absent in tests)."""

    current_engine = "FakeEngine"

    def __init__(self, host="stockfish", port=4081):
        self.host, self.port = host, port

    async def play(self, board, difficulty=10):
        return next(iter(board.legal_moves))

    async def analyse(self, board, depth=15):
        return {"score": None, "pv": [next(iter(board.legal_moves))]}

    async def get_hint(self, board, difficulty=10):
        return next(iter(board.legal_moves))

    async def configure_difficulty(self, difficulty):
        pass

    async def quit(self):
        pass


# --------------------------------------------------------------------------
# spec-level guarantees, parametrized over all 18 tools
# --------------------------------------------------------------------------

@pytest.mark.parametrize("tool_id", ALL_IDS)
def test_adapter_loads_with_pinned_method_count(tool_id):
    adapter = get_adapter(tool_id)
    assert adapter.tool_id == tool_id
    assert adapter.spec.id == tool_id
    assert len(adapter.spec.methods) == EXPECTED_METHOD_COUNTS[tool_id]
    assert 0 <= adapter.spec.rung <= 3
    assert adapter.spec.source == f"plugins/tools/{tool_id}/{tool_id}.py"


@pytest.mark.parametrize("tool_id", ALL_IDS)
def test_every_method_spec_well_formed(tool_id):
    adapter = get_adapter(tool_id)
    single = len(adapter.spec.methods) == 1
    seen_ids = set()
    for ms in adapter.spec.methods:
        # Contract id rule
        assert ms.id == (tool_id if single else f"{tool_id}.{ms.method}")
        assert ms.id not in seen_ids
        seen_ids.add(ms.id)
        # description must never be empty (22 docstring-less methods are
        # filled via ToolMeta.descriptions)
        assert ms.description.strip(), f"{ms.id} has an empty description"
        # output kind + timeout
        assert ms.output_kind in OUTPUT_KINDS
        assert isinstance(ms.timeout_s, int) and ms.timeout_s > 0
        # schema shape (JSON Schema draft-07 subset)
        schema = ms.input_schema
        assert schema["type"] == "object"
        assert isinstance(schema["properties"], dict)
        assert isinstance(schema["required"], list)
        assert set(schema["required"]) <= set(schema["properties"])
        for pname, prop in schema["properties"].items():
            assert isinstance(prop, dict), f"{ms.id}.{pname}"
            assert "type" in prop or "enum" in prop, f"{ms.id}.{pname}"
            assert not pname.startswith("__"), f"{ms.id} leaks dunder {pname}"


def test_manifest_totals_and_counts():
    manifest = build_manifest()
    counts = {t["id"]: len(t["methods"]) for t in manifest["tools"]}
    assert counts == EXPECTED_METHOD_COUNTS
    assert sum(counts.values()) == EXPECTED_TOTAL


def test_manifest_has_zero_empty_descriptions():
    manifest = build_manifest()
    empty = [
        m["id"]
        for t in manifest["tools"]
        for m in t["methods"]
        if not m["description"].strip()
    ]
    assert empty == []


def test_manifest_has_store_tracks_stores_registry():
    """has_store is sourced from the guarded m3llm_tools.stores.STORE_TOOLS
    import — it flips automatically once the stores package lands (Task 5)."""
    try:
        from m3llm_tools.stores import STORE_TOOLS
    except ImportError:
        STORE_TOOLS = ()
    manifest = build_manifest()
    for tool in manifest["tools"]:
        assert tool["has_store"] is (tool["id"] in tuple(STORE_TOOLS))


def test_openstreetmap_show_map_static_schema():
    adapter = get_adapter("openstreetmap")
    spec = next(m for m in adapter.spec.methods if m.method == "show_map")
    assert spec.output_kind == "ui-html"
    props = spec.input_schema["properties"]
    assert spec.input_schema["required"] == ["category", "results"]
    # category → the 8-value POICategory Literal
    assert props["category"]["type"] == "string"
    assert len(props["category"]["enum"]) == 8
    assert "Groceries" in props["category"]["enum"]
    # results → hand-written array-of-object schema for List[OsmPOI]
    results = props["results"]
    assert results["type"] == "array"
    items = results["items"]
    assert items["type"] == "object"
    assert set(items["properties"]) == {
        "name", "address", "description", "distance", "distance_unit",
        "lat", "lon", "osm_id", "osm_type",
    }
    assert items["properties"]["osm_type"]["enum"] == ["node", "way", "relation"]
    assert items["properties"]["distance_unit"]["enum"] == [
        "km", "mi", "kilometers", "miles",
    ]
    assert "name" in items["required"]


def test_openstreetmap_enum_params_become_choices():
    adapter = get_adapter("openstreetmap")
    stores = next(
        m for m in adapter.spec.methods
        if m.method == "find_stores_by_category_near_place"
    )
    props = stores.input_schema["properties"]
    assert props["category"]["type"] == "string" and props["category"]["enum"]
    assert props["setting"]["enum"] == ["urban", "suburban", "rural"]


def test_openstreetmap_tool_description_not_frontmatter_garbage():
    adapter = get_adapter("openstreetmap")
    desc = adapter.spec.description
    assert "author_url" not in desc and "license" not in desc
    assert desc.strip()


# --------------------------------------------------------------------------
# invoke-through-shims tests (per plan: every dunder-carrying tool must
# invoke without TypeError; all network monkeypatched)
# --------------------------------------------------------------------------

async def test_chitranj_start_game_tuple_html_plus_json_payload():
    adapter = get_adapter("chitranj")
    result = await adapter.invoke("start_chess_game", {"difficulty": 5})
    assert result.kind == "ui-html"
    assert isinstance(result.content, str)
    payload = result.meta["json_payload"]
    assert isinstance(payload, dict)
    assert payload["fen"]  # start position FEN present
    assert payload["turn"] == "white"


async def test_chitranj_make_move_with_fake_engine(monkeypatch):
    from m3llm_tools import registry

    mod = registry.load_tool_module("chitranj")
    monkeypatch.setattr(mod, "ChessEngine", FakeChessEngine)
    adapter = get_adapter("chitranj")
    startpos = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    result = await adapter.invoke(
        "make_chess_move", {"fen": startpos, "move": "e2e4", "difficulty": 5}
    )
    assert result.kind == "ui-html"
    payload = result.meta["json_payload"]
    assert isinstance(payload, dict)
    assert payload["user_move_uci"] == "e2e4"
    assert payload["stockfish_move_uci"]  # FakeEngine answered
    assert FakeChessEngine.current_engine in payload["message"] or payload["message"]


async def test_chitranj_list_puzzle_themes_without_supabase():
    adapter = get_adapter("chitranj")
    result = await adapter.invoke("list_puzzle_themes", {})
    assert result.kind == "ui-html"
    payload = result.meta["json_payload"]
    assert isinstance(payload, dict)
    assert payload["error"] is True  # Supabase not configured in tests


async def test_diagrams_text_and_embed_modes():
    adapter = get_adapter("diagrams")
    text = await adapter.invoke(
        "generate_schematic",
        {"mermaid_code": "graph TD; A-->B;", "title": "T", "mode": "text"},
    )
    assert text.kind == "text"
    assert "```mermaid" in text.content
    embed = await adapter.invoke(
        "generate_schematic",
        {"mermaid_code": "graph TD; A-->B;", "title": "T", "mode": "embed"},
    )
    assert embed.kind == "ui-html"
    assert "<!DOCTYPE html>" in embed.content


async def test_docx2pdf_event_call_deny_shim_no_type_error():
    """convert_docx_to_pdf declares __event_call__ — the deny shim must be
    injected without TypeError; unconfigured Supabase yields an error JSON."""
    adapter = get_adapter("docx2pdf")
    result = await adapter.invoke(
        "convert_docx_to_pdf", {"docx_url": "https://example.com/foo.docx"}
    )
    assert result.kind == "text"
    assert "error" in json.loads(result.content)


async def test_docx2pdf_sync_method_maps_value_error_to_upstream():
    adapter = get_adapter("docx2pdf")
    with pytest.raises(ToolError) as excinfo:
        await adapter.invoke("convert_to_pdf", {"docx_url": "https://example.com/x.docx"})
    assert excinfo.value.exit_code is ExitCode.UPSTREAM


async def test_football_tunisia_emitter_status_events_land_in_meta(monkeypatch):
    from m3llm_tools import registry

    mod = registry.load_tool_module("football_tunisia")

    async def fake_fetch(self, url, retries=2):
        return ""  # empty content → graceful "unavailable" branch, no network

    monkeypatch.setattr(mod.Tools, "_fetch_url", fake_fetch)
    adapter = get_adapter("football_tunisia")
    emitter = EventEmitterShim()
    result = await adapter.invoke("get_ligue1_standings", {}, emitter=emitter)
    assert isinstance(result, ToolResult)
    assert result.kind == "text"
    assert emitter.events, "status events expected"
    assert result.meta["status_events"] == emitter.events


async def test_gardener_search_plants_offline_and_env_valves(monkeypatch):
    monkeypatch.setenv("M3LLM_GARDENER_LOCALE", "fr")
    monkeypatch.setenv("M3LLM_GARDENER_DEFAULT_LOCATION", "Sfax")
    adapter = get_adapter("gardener")
    inst = adapter.instance()
    # module-level Valves + load_from_env + M3LLM_* overrides all applied
    assert inst.valves.locale == "fr"
    assert inst.valves.default_location == "Sfax"
    # no TREFLE_API_KEY → offline plant DB, zero network
    result = await adapter.invoke("search_plants", {"query": "tomato"})
    assert result.kind == "json"
    assert isinstance(result.content, dict)
    assert result.content.get("results")


async def test_illustration_all_providers_network_down(monkeypatch):
    from curl_cffi.requests.errors import RequestsError

    adapter = get_adapter("illustration")
    fake = RaisingSession(RequestsError("offline in tests"))
    monkeypatch.setattr(adapter.instance(), "session", fake)
    result = await adapter.invoke("search_illustrations", {"keywords": "cat"})
    assert result.kind == "text"
    body = json.loads(result.content)
    assert "error" in body  # every provider failed gracefully
    assert fake.calls  # providers did attempt HTTP (against the stub)


async def test_json2docx_list_templates_and_local_generation(tmp_path):
    adapter = get_adapter("json2docx")
    listed = await adapter.invoke("list_templates", {})
    assert listed.kind == "json"
    assert listed.content == ["cover_letter", "fiche", "resume"]

    out = tmp_path / "fiche.docx"
    result = await adapter.invoke(
        "generate_docx",
        {
            "template_name": "fiche",
            "content": {"title": "Fiche de test", "sections": []},
            "output_path": str(out),
        },
    )
    assert result.kind == "text"
    assert Path(result.content).exists()
    assert out.exists() and out.stat().st_size > 0


async def test_openstreetmap_user_dunder_and_show_map_pure_paths():
    adapter = get_adapter("openstreetmap")
    # __user__ → {} shim: the catch-all handler is pure and must not TypeError
    other = await adapter.invoke(
        "find_other_things_near_place",
        {"place": "Tunis, Tunisia", "setting": "urban", "category": "shoe repair"},
    )
    assert other.kind == "text"
    assert "No Results Found" in other.content

    poi = {
        "name": "Épicerie du coin",
        "address": "12 Rue de Marseille, Tunis",
        "description": "Small neighborhood grocery.",
        "distance": 0.4,
        "distance_unit": "km",
        "lat": 36.8065,
        "lon": 10.1815,
        "osm_id": "123456",
        "osm_type": "node",
    }
    result = await adapter.invoke(
        "show_map", {"category": "Groceries", "results": [poi]}
    )
    assert result.kind == "ui-html"
    # POI list is embedded via json.dumps (ensure_ascii) inside the map page
    assert '"osm_id": "123456"' in result.content
    assert "REPLACE_WITH_POI_RESULTS" not in result.content  # template filled
    assert "json_payload" not in result.meta  # plain HTMLResponse, not a tuple


async def test_openui_event_call_deny_shim_tolerated():
    """assume_yes=False → deny shim returns {"action": False}; the theme fetch
    must tolerate it (falls back to the light theme) instead of crashing."""
    adapter = get_adapter("openui")
    emitter = EventEmitterShim()
    result = await adapter.invoke(
        "render_openui",
        {"openui_lang_code": 'root = Card([TextContent("hi")])', "title": "Test"},
        assume_yes=False,
        emitter=emitter,
    )
    assert result.kind == "ui-html"
    assert isinstance(result.meta["json_payload"], str)
    assert emitter.events  # Rendering…/Rendered status events
    assert result.meta["status_events"] == emitter.events


async def test_openui_event_call_confirm_shim_tolerated():
    adapter = get_adapter("openui")
    result = await adapter.invoke(
        "render_openui",
        {"openui_lang_code": 'root = Card([TextContent("hi")])'},
        assume_yes=True,
    )
    assert result.kind == "ui-html"


async def test_tunisian_ads_session_errors_return_json_envelope(monkeypatch):
    import requests

    adapter = get_adapter("tunisian_ads")
    fake = RaisingSession(requests.RequestException("offline in tests"))
    monkeypatch.setattr(adapter.instance(), "session", fake)
    result = await adapter.invoke(
        "search_ads", {"category": "autres", "sites": ["tayara"]}
    )
    assert result.kind == "text"
    body = json.loads(result.content)
    assert body["total_results"] == 0
    assert body["errors"]
    assert fake.calls


async def test_tunisian_devoirs_session_errors_return_json_envelope(monkeypatch):
    import requests

    adapter = get_adapter("tunisian_devoirs")
    fake = RaisingSession(requests.RequestException("offline in tests"))
    monkeypatch.setattr(adapter.instance(), "session", fake)
    result = await adapter.invoke(
        "search_devoirs", {"level": "bac", "sites": ["reviserbac"]}
    )
    assert result.kind == "text"
    body = json.loads(result.content)
    assert body["total_results"] == 0
    assert body["errors"]


async def test_tunisian_islamic_pure_audio_and_prayer_times_with_emitter(monkeypatch):
    adapter = get_adapter("tunisian_islamic_tools")
    # get_quran_audio builds EveryAyah CDN URLs — no network at all
    audio = await adapter.invoke("get_quran_audio", {"surah": 1, "ayah": 2})
    assert audio.kind == "text"
    audio_body = json.loads(audio.content)
    assert audio_body["audio_url"].endswith(".mp3")
    assert audio_body["source"] == "EveryAyah.com"

    # get_prayer_times: __event_emitter__ shim + canned Aladhan payload
    aladhan = {
        "data": {
            "timings": {
                "Fajr": "05:12", "Sunrise": "06:40", "Dhuhr": "12:20",
                "Asr": "15:30", "Maghrib": "18:00", "Isha": "19:30",
            },
            "date": {"hijri": {"date": "1447-05-10"}},
        }
    }
    monkeypatch.setattr(adapter.instance(), "session", PayloadSession(aladhan))
    emitter = EventEmitterShim()
    prayer = await adapter.invoke("get_prayer_times", {}, emitter=emitter)
    assert prayer.kind == "text"  # JSON string; the HTML card rides the emitter
    body = json.loads(prayer.content)
    assert body["timings"]["Fajr"]["fr"] == "05:12"
    assert emitter.events and emitter.events[0]["type"] == "message"
    assert prayer.meta["status_events"] == emitter.events


async def test_tunisian_islamic_unknown_city_short_circuits():
    adapter = get_adapter("tunisian_islamic_tools")
    result = await adapter.invoke("get_prayer_times", {"city": "atlantis"})
    assert result.kind == "text"
    assert "error" in json.loads(result.content)


async def test_tunisian_news_fetch_source_patched_offline(monkeypatch):
    from m3llm_tools import registry

    mod = registry.load_tool_module("tunisian_news")

    async def fake_fetch_source(self, source_key, source_config):
        return []

    monkeypatch.setattr(mod.Tools, "_fetch_source", fake_fetch_source)
    adapter = get_adapter("tunisian_news")
    result = await adapter.invoke("get_tunisia_news", {"max_articles": 2})
    assert result.kind == "text"
    body = json.loads(result.content)
    assert body["count"] == 0
    assert body["articles"] == []


async def test_visuals_core_render_table_text_and_embed():
    adapter = get_adapter("visuals_core")
    rows = [{"Name": "A", "Score": 1}, {"Name": "B", "Score": 2}]
    text = await adapter.invoke(
        "render_table", {"rows": rows, "title": "Scores", "mode": "text"}
    )
    assert text.kind == "text"
    assert "Name" in text.content
    embed = await adapter.invoke(
        "render_table", {"rows": rows, "title": "Scores", "mode": "embed"}
    )
    assert embed.kind == "ui-html"
    bar = await adapter.invoke(
        "render_bar_chart", {"x": ["a", "b"], "y": [3, 5], "title": "Bars"}
    )
    assert isinstance(bar, ToolResult) and bar.kind in OUTPUT_KINDS


async def test_weather_emitter_shim_no_location_short_circuit():
    """No default location configured → graceful bilingual prompt through the
    emitter shim, zero network."""
    adapter = get_adapter("weather")
    emitter = EventEmitterShim()
    result = await adapter.invoke("get_weather", {}, emitter=emitter)
    assert result.kind == "text"
    assert "مétéo" in result.content or "الطقس" in result.content
    assert emitter.events
    assert result.meta["status_events"] == emitter.events
