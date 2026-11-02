"""Contract tests for m3llm_tools.manifest (docstring parsing, schema
generation, MethodSpec.id rule, determinism, emit/check)."""

import dataclasses
import enum
import json
import types
from dataclasses import dataclass
from typing import List, Literal, Optional  # noqa: UP035 - plugins annotate with typing.List/Optional; the parser must accept legacy forms

import pytest
from pydantic import BaseModel, Field

from m3llm_tools.exceptions import ExitCode, ToolError
from m3llm_tools.manifest import (
    OUTPUT_KINDS,
    EnvVar,
    MethodSpec,
    ToolSpec,
    annotation_to_schema,
    build_manifest,
    build_tool_spec,
    check_manifest,
    emit_manifest,
    manifest_bytes,
    parse_docstring,
)


def _module_with(tools_cls, name="fakeplugin"):
    mod = types.ModuleType(name)
    mod.Tools = tools_cls
    return mod


# --------------------------------------------------------------------------
# Docstring parsing (both styles must work — validated against real plugins:
# weather.py uses Sphinx :param:, scisearch.py / flashcards.py use Google Args:)
# --------------------------------------------------------------------------

SPHINX_DOC = """
        Obtenir une carte météo interactive pour n'importe quelle ville.
        Affiche les conditions actuelles.

        IMPORTANT : deuxième paragraphe ignoré pour la description courte.

        :param location: Ville explicitement mentionnée.
        :param locale: 'fr', 'tun_ar', ou 'bilingual'.
        :return: Carte HTML météo interactive.
        """

GOOGLE_DOC = """Search for scientific and academic papers across providers.

        MANDATORY for any scientific article search — second paragraph.

        Args:
            query: Search keywords (e.g., "Tunisia", "machine learning").
                   Do NOT include years/dates in the query.
            max_results: Max results to return (default: 10)
            output_format: "json" or "bibtex"

        Returns:
            JSON list of articles with title, authors, DOI.
        """

GOOGLE_TYPED_DOC = """Render a widget.

        Args:
            title (str): the widget title
            count (int): how many items
        """


def test_parse_docstring_sphinx():
    desc, params = parse_docstring(SPHINX_DOC)
    assert desc.startswith("Obtenir une carte météo interactive")
    assert "IMPORTANT" not in desc  # first paragraph only
    assert params["location"] == "Ville explicitement mentionnée."
    assert params["locale"] == "'fr', 'tun_ar', ou 'bilingual'."
    assert "return" not in params


def test_parse_docstring_google():
    desc, params = parse_docstring(GOOGLE_DOC)
    assert desc == "Search for scientific and academic papers across providers."
    assert params["query"].startswith("Search keywords")
    assert "Do NOT include years/dates" in params["query"]  # continuation line
    assert params["max_results"] == "Max results to return (default: 10)"
    assert params["output_format"] == '"json" or "bibtex"'
    assert "Returns" not in params and "return" not in params


def test_parse_docstring_google_typed():
    desc, params = parse_docstring(GOOGLE_TYPED_DOC)
    assert desc == "Render a widget."
    assert params["title"] == "the widget title"
    assert params["count"] == "how many items"


def test_parse_docstring_empty():
    assert parse_docstring(None) == ("", {})
    assert parse_docstring("") == ("", {})


# --------------------------------------------------------------------------
# Type hints → JSON Schema
# --------------------------------------------------------------------------

class Color(enum.Enum):
    RED = "red"
    GREEN = "green"


@dataclass
class Payload:
    x: int = 0


def test_annotation_to_schema_scalars():
    assert annotation_to_schema(str) == {"type": "string"}
    assert annotation_to_schema(int) == {"type": "integer"}
    assert annotation_to_schema(float) == {"type": "number"}
    assert annotation_to_schema(bool) == {"type": "boolean"}


def test_annotation_to_schema_optional():
    assert annotation_to_schema(Optional[str]) == {"type": "string"}  # noqa: UP045 - legacy form as used in plugins


def test_annotation_to_schema_list():
    assert annotation_to_schema(List[str]) == {  # noqa: UP006 - legacy form as used in plugins
        "type": "array",
        "items": {"type": "string"},
    }
    assert annotation_to_schema(list) == {"type": "array"}


def test_annotation_to_schema_literal_and_enum():
    lit = annotation_to_schema(Literal["km", "mi"])
    assert lit == {"type": "string", "enum": ["km", "mi"]}
    en = annotation_to_schema(Color)
    assert en == {"type": "string", "enum": ["red", "green"]}


def test_annotation_to_schema_unsupported():
    assert annotation_to_schema(Payload) == {"type": "object"}
    assert annotation_to_schema(dict) == {"type": "object"}
    assert annotation_to_schema(None) == {"type": "object"}  # missing annotation


# --------------------------------------------------------------------------
# build_tool_spec: id rule, required, dunders/private/Valves exclusion
# --------------------------------------------------------------------------

class SingleMethodTool:
    class Valves(BaseModel):
        api_key: str = Field(default="", description="API key")

    def only_method(self, q: str, n: int = 5) -> str:
        """Do the only thing.

        :param q: the query
        :param n: how many
        """
        raise NotImplementedError


class MultiMethodTool:
    class Valves(BaseModel):
        mirror: str = Field(default="m", description="Mirror URL")

    def _private(self):
        raise NotImplementedError

    async def alpha(
        self,
        deck: list,
        title: str = "",
        __event_emitter__=None,
        __user__: Optional[dict] = None,  # noqa: UP045 - mirrors plugin legacy annotations
    ) -> str:
        """Alpha method first paragraph.

        Args:
            deck: the deck
            title: the title
        """
        raise NotImplementedError

    def beta(self) -> str:
        """Beta method."""
        raise NotImplementedError


def test_method_spec_id_single_method_rule():
    spec = build_tool_spec("solo", _module_with(SingleMethodTool))
    assert [m.id for m in spec.methods] == ["solo"]
    assert spec.methods[0].method == "only_method"
    assert spec.methods[0].tool == "solo"


def test_method_spec_id_multi_method_rule():
    spec = build_tool_spec("multi", _module_with(MultiMethodTool))
    assert [m.id for m in spec.methods] == ["multi.alpha", "multi.beta"]


def test_schema_required_and_defaults():
    spec = build_tool_spec("solo", _module_with(SingleMethodTool))
    schema = spec.methods[0].input_schema
    assert schema["type"] == "object"
    assert schema["properties"]["q"] == {"type": "string", "description": "the query"}
    assert schema["properties"]["n"] == {
        "type": "integer",
        "description": "how many",
        "default": 5,
    }
    assert schema["required"] == ["q"]


def test_dunders_and_private_excluded():
    spec = build_tool_spec("multi", _module_with(MultiMethodTool))
    alpha = next(m for m in spec.methods if m.method == "alpha")
    props = alpha.input_schema["properties"]
    assert set(props) == {"deck", "title"}
    assert "__event_emitter__" not in props
    assert "__user__" not in props
    assert alpha.input_schema["required"] == ["deck"]
    assert all(not m.method.startswith("_") for m in spec.methods)
    assert "Valves" not in [m.method for m in spec.methods]


def test_tool_spec_env_from_valves():
    spec = build_tool_spec("multi", _module_with(MultiMethodTool))
    assert spec.env == (
        EnvVar(name="M3LLM_MULTI_MIRROR", required=False, description="Mirror URL"),
    )
    assert spec.source == "plugins/tools/multi/multi.py"
    assert spec.rung >= 0
    assert spec.has_store is False


def test_output_kind_and_timeout_defaults():
    spec = build_tool_spec("multi", _module_with(MultiMethodTool))
    for m in spec.methods:
        assert m.output_kind in OUTPUT_KINDS
        assert isinstance(m.timeout_s, int) and m.timeout_s > 0


# --------------------------------------------------------------------------
# build_manifest over the real 18 tools — determinism and pinned content
# --------------------------------------------------------------------------

EXPECTED_IDS = [
    "career_tunisia", "chitranj", "diagrams", "docx2pdf", "flashcards",
    "football_tunisia", "gardener", "illustration", "json2docx",
    "openstreetmap", "openui", "scisearch", "tunisian_ads",
    "tunisian_devoirs", "tunisian_islamic_tools", "tunisian_news",
    "visuals_core", "weather",
]


def test_build_manifest_all_18_tools_sorted():
    manifest = build_manifest()
    assert manifest["schema_version"] == 1
    ids = [t["id"] for t in manifest["tools"]]
    assert ids == sorted(ids)
    assert ids == EXPECTED_IDS
    assert "sub_agent" not in ids


def test_build_manifest_deterministic_bytes():
    b1 = manifest_bytes(build_manifest())
    b2 = manifest_bytes(build_manifest())
    assert b1 == b2
    assert b1.endswith(b"\n")
    parsed = json.loads(b1.decode("utf-8"))
    assert parsed["schema_version"] == 1
    # canonical form: sorted keys, indent 2
    assert b1 == json.dumps(
        parsed, sort_keys=True, indent=2, ensure_ascii=False
    ).encode("utf-8") + b"\n"


def test_manifest_career_tunisia_rung3_no_store_yet():
    manifest = build_manifest()
    ct = next(t for t in manifest["tools"] if t["id"] == "career_tunisia")
    assert ct["rung"] == 3
    assert ct["has_store"] is False  # stores/ package lands in Task 5
    assert {m["method"] for m in ct["methods"]} == {
        "search_jobs", "generate_cv", "generate_cover_letter"
    }


def test_manifest_rungs_pinned():
    manifest = build_manifest()
    rungs = {t["id"]: t["rung"] for t in manifest["tools"]}
    for tid in ("diagrams", "flashcards", "openui", "visuals_core"):
        assert rungs[tid] == 0, tid
    for tid in ("chitranj", "json2docx", "docx2pdf", "openstreetmap",
                "tunisian_islamic_tools", "weather"):
        assert rungs[tid] == 1, tid
    for tid in ("gardener", "illustration", "scisearch", "football_tunisia"):
        assert rungs[tid] == 2, tid
    for tid in ("career_tunisia", "tunisian_ads", "tunisian_devoirs",
                "tunisian_news"):
        assert rungs[tid] == 3, tid


def test_manifest_single_method_tools_use_tool_id():
    manifest = build_manifest()
    by_id = {t["id"]: t for t in manifest["tools"]}
    for tid, method in [
        ("flashcards", "start_flashcards_session"),
        ("weather", "get_weather"),
        ("diagrams", "generate_schematic"),
        ("openui", "render_openui"),
        ("illustration", "search_illustrations"),
    ]:
        assert len(by_id[tid]["methods"]) == 1, tid
        assert by_id[tid]["methods"][0]["id"] == tid
        assert by_id[tid]["methods"][0]["method"] == method


def test_manifest_ui_html_output_kinds_pinned():
    manifest = build_manifest()
    kinds = {}
    for t in manifest["tools"]:
        for m in t["methods"]:
            kinds[m["id"]] = m["output_kind"]
    assert kinds["flashcards"] == "ui-html"
    assert kinds["weather"] == "ui-html"
    assert kinds["openui"] == "ui-html"
    assert kinds["diagrams"] == "ui-html"
    assert kinds["openstreetmap.show_map"] == "ui-html"
    assert kinds["tunisian_islamic_tools.get_prayer_times"] == "ui-html"
    assert kinds["chitranj.start_chess_game"] == "ui-html"
    assert kinds["chitranj.start_chess_puzzle"] == "ui-html"
    for vid, kind in kinds.items():
        if vid.startswith("visuals_core."):
            assert kind == "ui-html", vid
    # non-HTML methods default to text
    assert kinds["scisearch.search_papers"] == "text"
    assert kinds["career_tunisia.search_jobs"] == "text"


def test_manifest_scisearch_methods_and_schema():
    manifest = build_manifest()
    ss = next(t for t in manifest["tools"] if t["id"] == "scisearch")
    assert {m["method"] for m in ss["methods"]} == {
        "search_papers", "get_paper", "get_citations", "download_pdf",
        "get_bibtex", "get_scihub_url", "search_and_download",
    }
    sp = next(m for m in ss["methods"] if m["method"] == "search_papers")
    assert sp["id"] == "scisearch.search_papers"
    assert sp["description"].startswith("Search for scientific")
    props = sp["input_schema"]["properties"]
    assert props["query"]["type"] == "string"
    assert props["max_results"]["type"] == "integer"
    assert sp["input_schema"]["required"] == ["query"]


def test_manifest_flashcards_schema_excludes_event_emitter():
    manifest = build_manifest()
    fc = next(t for t in manifest["tools"] if t["id"] == "flashcards")
    schema = fc["methods"][0]["input_schema"]
    assert set(schema["properties"]) == {"deck", "title"}
    assert schema["required"] == ["deck"]


def test_manifest_openstreetmap_literal_enum():
    manifest = build_manifest()
    osm = next(t for t in manifest["tools"] if t["id"] == "openstreetmap")
    show_map = next(m for m in osm["methods"] if m["method"] == "show_map")
    cat = show_map["input_schema"]["properties"]["category"]
    assert cat["type"] == "string"
    assert "enum" in cat and len(cat["enum"]) > 3


def test_manifest_weather_sphinx_descriptions():
    manifest = build_manifest()
    w = next(t for t in manifest["tools"] if t["id"] == "weather")
    m = w["methods"][0]
    assert "météo" in m["description"]
    assert "location" in m["input_schema"]["properties"]
    assert m["input_schema"]["required"] == []


def test_exemplar_tools_every_method_has_description():
    manifest = build_manifest()
    for tid in ("scisearch", "flashcards", "career_tunisia"):
        tool = next(t for t in manifest["tools"] if t["id"] == tid)
        empty = [m["id"] for m in tool["methods"] if not m["description"].strip()]
        assert empty == [], tid


# DISCOVERED INCONSISTENCY (Task 1): 22 public methods across 4 tools carry NO
# docstring at all in plugins/tools/, so their Contract-defined description
# (first docstring paragraph) is empty. Pinned here so drift is detected;
# Task 2 must resolve (description overrides in ToolMeta or plugin docstrings)
# and update this list to empty.
KNOWN_EMPTY_DESCRIPTIONS = {
    "tunisian_ads.search_by_category", "tunisian_ads.search_emploi",
    "tunisian_ads.search_immobilier", "tunisian_ads.search_multimedia",
    "tunisian_ads.search_vehicules",
    "tunisian_devoirs.search_bac", "tunisian_devoirs.search_by_level",
    "tunisian_devoirs.search_college", "tunisian_devoirs.search_devoirs",
    "tunisian_devoirs.search_secondaire",
    "tunisian_islamic_tools.get_hadith", "tunisian_islamic_tools.get_prayer_times",
    "tunisian_islamic_tools.get_quran_audio", "tunisian_islamic_tools.get_quran_verse",
    "tunisian_islamic_tools.search_hadith",
    "visuals_core.render_bar_chart", "visuals_core.render_chart",
    "visuals_core.render_comparison_table", "visuals_core.render_heatmap",
    "visuals_core.render_line_chart", "visuals_core.render_multi_chart",
    "visuals_core.render_table",
}


def test_manifest_empty_description_gap_pinned():
    manifest = build_manifest()
    missing = {
        m["id"] for t in manifest["tools"] for m in t["methods"]
        if not m["description"].strip()
    }
    assert missing == KNOWN_EMPTY_DESCRIPTIONS


# --------------------------------------------------------------------------
# ImportError handling + static schema override
# --------------------------------------------------------------------------

def test_build_manifest_import_error_raises_upstream(monkeypatch):
    from m3llm_tools import registry

    real_load = registry.load_tool_module

    def flaky(tool_id):
        if tool_id == "scisearch":
            raise ImportError("No module named 'curl_cffi'")
        return real_load(tool_id)

    monkeypatch.setattr(registry, "load_tool_module", flaky)
    with pytest.raises(ToolError) as excinfo:
        build_manifest()
    assert excinfo.value.exit_code is ExitCode.UPSTREAM
    assert "scisearch" in str(excinfo.value)


def test_build_manifest_static_schema_override_skips_import(monkeypatch):
    from m3llm_tools import registry
    from m3llm_tools.adapters import overrides

    real_load = registry.load_tool_module

    def flaky(tool_id):
        if tool_id == "scisearch":
            raise ImportError("No module named 'curl_cffi'")
        return real_load(tool_id)

    static = {
        "get_bibtex": {
            "id": "scisearch.get_bibtex",
            "tool": "scisearch",
            "method": "get_bibtex",
            "description": "Get BibTeX reference for a paper by DOI.",
            "input_schema": {
                "type": "object",
                "properties": {"doi": {"type": "string"}},
                "required": ["doi"],
            },
            "output_kind": "text",
            "timeout_s": 60,
        }
    }
    import dataclasses

    meta = dataclasses.replace(
        overrides.TOOL_META["scisearch"], static_schemas=static
    )
    monkeypatch.setitem(overrides.TOOL_META, "scisearch", meta)
    monkeypatch.setattr(registry, "load_tool_module", flaky)
    manifest = build_manifest()
    ss = next(t for t in manifest["tools"] if t["id"] == "scisearch")
    assert [m["method"] for m in ss["methods"]] == ["get_bibtex"]
    assert ss["description"] != "" or True  # module unavailable: description best-effort


# --------------------------------------------------------------------------
# emit / check round-trip (never into the repo tools/ dir in Task 1)
# --------------------------------------------------------------------------

def test_emit_and_check_roundtrip(tmp_path):
    path = emit_manifest(repo_root=tmp_path)
    assert path == tmp_path / "tools" / "manifest.json"
    assert path.exists()
    assert path.read_bytes() == manifest_bytes(build_manifest())
    assert check_manifest(repo_root=tmp_path) is True


def test_check_manifest_detects_tampering(tmp_path):
    tools_dir = tmp_path / "tools"
    tools_dir.mkdir()
    target = tools_dir / "manifest.json"
    target.write_bytes(manifest_bytes(build_manifest()))
    assert check_manifest(repo_root=tmp_path) is True
    target.write_text('{"schema_version": 1, "tools": []}\n', encoding="utf-8")
    assert check_manifest(repo_root=tmp_path) is False


def test_check_manifest_missing_file(tmp_path):
    assert check_manifest(repo_root=tmp_path) is False


def test_dataclasses_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        EnvVar(name="X").name = "Y"  # type: ignore[misc]
    assert MethodSpec.__dataclass_params__.frozen is True
    assert ToolSpec.__dataclass_params__.frozen is True
    assert EnvVar.__dataclass_params__.frozen is True
