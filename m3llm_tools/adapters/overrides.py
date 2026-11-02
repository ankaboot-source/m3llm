"""Per-tool override tables for the generic adapter (Contract: overrides.py).

Rungs are pinned by ``doc/migration/tool-rungs.md`` (AC-4); the
``career_tunisia`` rung conflict is resolved per the plan: rung=3 (highest
applicable), with the rung-1 transform half recorded in ``notes``.

ui-html output kinds are pinned by the Contract for every method that returns
embeddable HTML (``HTMLResponse`` or an HTML string).
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolMeta:
    rung: int
    # method name → output kind override ("text" | "json" | "ui-html")
    output_kind_defaults: dict[str, str] = field(default_factory=dict)
    # method name → timeout override in seconds (default: manifest.DEFAULT_TIMEOUT_S)
    timeouts: dict[str, int] = field(default_factory=dict)
    exclude_methods: tuple[str, ...] = ()
    # method name → full MethodSpec-dict; lets the manifest build without
    # importing, and (Task 2) overrides individual methods' input_schema even
    # when the module imports fine (openstreetmap.show_map's List[OsmPOI]).
    static_schemas: dict[str, dict] = field(default_factory=dict)
    # method name → description override (Contract ext; fills the 22 methods
    # that carry no docstring in plugins/tools/)
    descriptions: dict[str, str] = field(default_factory=dict)
    notes: str = ""


# Class-attribute names on Tools classes that are callable but are NOT tool
# methods (OWUI Valves/Meta configuration classes).
EXCLUDED_METHODS: frozenset[str] = frozenset({"Valves", "UserValves", "Meta"})


def _ui_html(*methods: str) -> dict[str, str]:
    return {m: "ui-html" for m in methods}


# chitranj methods verified (AST scan) to return (HTMLResponse, dict) tuples
# or HTMLResponse: the board/puzzle visual surface.
_CHITRANJ_HTML = _ui_html(
    "start_chess_game",
    "start_chess_puzzle",
    "try_puzzle_solution",
    "get_puzzle_hint",
    "reveal_puzzle_solution",
    "list_puzzle_themes",
    "start_theme_puzzle",
    "get_puzzle_count",
    "get_lesson_exercise",
)

_VISUALS_HTML = _ui_html(
    "render_bar_chart",
    "render_chart",
    "render_comparison_table",
    "render_flowchart",
    "render_heatmap",
    "render_line_chart",
    "render_multi_chart",
    "render_table",
    "render_timeline",
    "render_tree",
)

# openstreetmap.show_map takes List[OsmPOI] (pydantic model) — the generic
# unsupported→object rule would erase the POI shape, so the array-of-object
# schema is hand-written here (mirrors the OsmPOI/POICategory/NWR definitions
# in plugins/tools/openstreetmap/openstreetmap.py exactly).
_SHOW_MAP_STATIC_SCHEMA: dict = {
    "input_schema": {
        "type": "object",
        "properties": {
            "category": {
                "type": "string",
                "enum": [
                    "Groceries",
                    "Recreation",
                    "Restaurants & Bars",
                    "Travel & Tourism",
                    "Healthcare",
                    "Education & Schools",
                    "Fuel & EV Charging",
                    "Religious Locations",
                ],
                "description": "Results category searched for.",
            },
            "results": {
                "type": "array",
                "description": (
                    "Point of Interest (POI) results from a previous "
                    "search function call."
                ),
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name of the Point of Interest.",
                        },
                        "address": {
                            "type": ["string", "null"],
                            "description": "Address of the Point of Interest.",
                        },
                        "description": {
                            "type": "string",
                            "description": (
                                "Useful one sentence description of the Point "
                                "of Interest, containing important or unique "
                                "information. Do not put distance here."
                            ),
                        },
                        "distance": {
                            "type": "number",
                            "description": (
                                "Distance in km or miles from the search "
                                "location."
                            ),
                        },
                        "distance_unit": {
                            "type": "string",
                            "enum": ["km", "mi", "kilometers", "miles"],
                            "description": "Unit of distance.",
                        },
                        "lat": {
                            "type": "number",
                            "description": "Latitude of the Point of Interest.",
                        },
                        "lon": {
                            "type": "number",
                            "description": "Longitude of the Point of Interest.",
                        },
                        "osm_id": {
                            "type": "string",
                            "description": (
                                "OpenStreetMap ID of the Point of Interest."
                            ),
                        },
                        "osm_type": {
                            "type": "string",
                            "enum": ["node", "way", "relation"],
                            "description": (
                                "OpenStreetMap entity type of the Point of "
                                "Interest."
                            ),
                        },
                    },
                    "required": [
                        "name",
                        "address",
                        "description",
                        "distance",
                        "distance_unit",
                        "lat",
                        "lon",
                        "osm_id",
                        "osm_type",
                    ],
                },
            },
        },
        "required": ["category", "results"],
    },
}

TOOL_META: dict[str, ToolMeta] = {
    "career_tunisia": ToolMeta(
        rung=3,
        notes=(
            "Spans rung 1 (CV/cover-letter transform half, via json2docx) and "
            "rung 3 (7 job-board scraper corpus); assigned the highest "
            "applicable rung per doc/migration/tool-rungs.md. Store lands in "
            "Task 5 (has_store via m3llm_tools.stores.STORE_TOOLS). Scrapers "
            "use curl_cffi; search_jobs is slow (7 boards x request_delay)."
        ),
    ),
    "chitranj": ToolMeta(
        rung=1,
        output_kind_defaults=_CHITRANJ_HTML,
        notes=(
            "HTML methods return (HTMLResponse, dict) tuples — the registry "
            "maps the HTML to ui-html content and keeps the JSON half in "
            "meta['json_payload']. Stockfish TCP is optional (Sunfish "
            "fallback); engine methods must be monkeypatched in unit tests."
        ),
    ),
    "diagrams": ToolMeta(
        rung=0,
        output_kind_defaults=_ui_html("generate_schematic"),
        notes="Single method — MethodSpec.id is 'diagrams'.",
    ),
    "docx2pdf": ToolMeta(
        rung=1,
        notes=(
            "Depends on pdfitdown (installed in bootstrap venv, so no "
            "static_schemas entry needed). Downloads DOCX from Supabase "
            "Storage and uploads the PDF back."
        ),
    ),
    "flashcards": ToolMeta(
        rung=0,
        output_kind_defaults=_ui_html("start_flashcards_session"),
        notes=(
            "Single method — MethodSpec.id is 'flashcards'. Has an unused "
            "__event_emitter__ param (shim must inject only when present). "
            "Validation failures return a JSON error string (kind text), not "
            "HTML."
        ),
    ),
    "football_tunisia": ToolMeta(
        rung=2,
        notes=(
            "13 methods emitting OWUI status events via __event_emitter__ — "
            "the shim collects them into ToolResult.meta['status_events']."
        ),
    ),
    "gardener": ToolMeta(
        rung=2,
        notes=(
            "Module-level Valves class (not nested in Tools) with its own "
            "load_from_env(); M3LLM_GARDENER_* overrides apply on top. "
            "Cross-imports replace_exact_words from "
            "plugins.functions.msa_tunisien_filter (repo root on sys.path; "
            "Task 3 keeps that path valid)."
        ),
    ),
    "illustration": ToolMeta(
        rung=2,
        notes="Single method — MethodSpec.id is 'illustration'.",
    ),
    "json2docx": ToolMeta(
        rung=1,
        notes="Local python-docx generator; optional Supabase Storage upload.",
    ),
    "openstreetmap": ToolMeta(
        rung=1,
        output_kind_defaults=_ui_html("show_map"),
        static_schemas={"show_map": _SHOW_MAP_STATIC_SCHEMA},
        notes=(
            "15 methods. show_map takes List[OsmPOI] (pydantic) — kept on the "
            "LLM surface with a hand-written array-of-object static_schema; "
            "POICategory/UrbanSetting Literal aliases map to string enums. "
            "__user__ is injected as {} (UserValves read behind a 'valves' "
            "key guard). OsmEventEmitter seam left intact — it wraps the "
            "adapter's __event_emitter__ shim. The "
            "required_open_webui_version frontmatter line was removed (AC-2)."
        ),
    ),
    "openui": ToolMeta(
        rung=0,
        output_kind_defaults=_ui_html("render_openui"),
        notes=(
            "Single method — MethodSpec.id is 'openui'. Uses __event_call__ "
            "for theme fetching — verified tolerant of the deny-shim "
            "({'action': False} → _normalize_theme falls back to 'light', "
            "and the whole fetch is wrapped in try/except). Returns "
            "(HTMLResponse, str): HTML → ui-html content, the model "
            "instruction string → meta['json_payload']."
        ),
    ),
    "scisearch": ToolMeta(
        rung=2,
        notes=(
            "7 async methods. Set M3LLM_SCISEARCH_USE_SCIMESH=false in unit "
            "tests to bypass the scimesh subprocess path. Flagged "
            "highest-leverage future rung-3 candidate (tool-rungs.md §5.1)."
        ),
    ),
    "tunisian_ads": ToolMeta(
        rung=3,
        descriptions={
            "search_by_category": (
                "Search all enabled Tunisian classifieds portals by category "
                "(shortcut for search_ads)."
            ),
            "search_emploi": (
                "Search Tunisian job listings (category 'emploi'), optionally "
                "restricted to a publication date (YYYY-MM-DD)."
            ),
            "search_immobilier": (
                "Search Tunisian real-estate listings (category "
                "'immobilier'), optionally restricted to a publication date "
                "(YYYY-MM-DD)."
            ),
            "search_multimedia": (
                "Search Tunisian multimedia listings (category 'multimédia'), "
                "optionally restricted to a publication date (YYYY-MM-DD)."
            ),
            "search_vehicules": (
                "Search Tunisian vehicle listings (category 'véhicules'), "
                "optionally restricted to a publication date (YYYY-MM-DD)."
            ),
        },
        notes="16 classifieds portals; store deferred past P1 (framework + career_tunisia exemplar only).",
    ),
    "tunisian_devoirs": ToolMeta(
        rung=3,
        descriptions={
            "search_bac": (
                "Shortcut searching baccalauréat exam subjects and devoirs, "
                "optionally filtered by subject and year."
            ),
            "search_by_level": (
                "Shortcut for search_devoirs filtered by study level "
                "(optionally by subject and classe)."
            ),
            "search_college": (
                "Shortcut searching collège-level devoirs by level "
                "(optionally by subject and classe)."
            ),
            "search_devoirs": (
                "Search Tunisian education sites for devoirs, séries, cours "
                "and exam subjects by level, subject, document type, "
                "trimester, section and year."
            ),
            "search_secondaire": (
                "Shortcut searching secondaire-level devoirs by level and "
                "optional subject."
            ),
        },
        notes="6 education sites; store deferred past P1.",
    ),
    "tunisian_islamic_tools": ToolMeta(
        rung=1,
        output_kind_defaults=_ui_html("get_prayer_times"),
        descriptions={
            "get_hadith": (
                "Fetch a single hadith by collection and number (Arabic or "
                "French edition) as JSON."
            ),
            "get_prayer_times": (
                "Prayer times for a Tunisian city via the Aladhan API; the "
                "rich HTML card is emitted through __event_emitter__ when "
                "rich_ui is enabled."
            ),
            "get_quran_audio": (
                "Build the EveryAyah.com MP3 recitation URL for a surah or "
                "surah:ayah with the chosen reciter (no network call)."
            ),
            "get_quran_verse": (
                "Fetch a Quran verse (surah 1-114, ayah) in Arabic via the "
                "AlQuran CDN API as JSON."
            ),
            "search_hadith": (
                "Keyword-search the hadith collections (tashkeel-"
                "insensitive), returning up to 20 matches as JSON."
            ),
        },
        notes="get_prayer_times returns an HTML card string when rich_ui=True.",
    ),
    "tunisian_news": ToolMeta(
        rung=3,
        notes="~25 RSS/scraped sources; store deferred past P1.",
    ),
    "visuals_core": ToolMeta(
        rung=0,
        output_kind_defaults=_VISUALS_HTML,
        descriptions={
            "render_bar_chart": (
                "Render an ASCII bar chart from x labels and y values."
            ),
            "render_chart": (
                "Render a single-series chart (bar, line or scatter) as "
                "text/ASCII or an embeddable Plotly HTML page."
            ),
            "render_comparison_table": (
                "Render a comparison table scoring items against criteria, "
                "optionally highlighting the best values."
            ),
            "render_heatmap": (
                "Render a heatmap of a 2D matrix with row/column labels, as "
                "text or an embeddable HTML page."
            ),
            "render_line_chart": (
                "Render an ASCII line chart from x and y values."
            ),
            "render_multi_chart": (
                "Render a multi-series chart as text/ASCII or an embeddable "
                "Plotly HTML page."
            ),
            "render_table": (
                "Render a list of row objects as a Markdown/text table or an "
                "embeddable HTML table."
            ),
        },
        notes=(
            "All render_* methods are embed-capable (HTMLResponse when "
            "allow_external_cdn, else text) — declared ui-html. The "
            "required_open_webui_version frontmatter line was removed (AC-2)."
        ),
    ),
    "weather": ToolMeta(
        rung=1,
        output_kind_defaults=_ui_html("get_weather"),
        notes=(
            "Single method — MethodSpec.id is 'weather'. Returns an HTML "
            "card string (Sphinx-style :param: docstrings)."
        ),
    ),
}
