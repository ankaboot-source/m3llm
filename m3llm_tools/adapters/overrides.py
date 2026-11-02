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
    # method name → full MethodSpec-dict; lets the manifest build without importing
    static_schemas: dict[str, dict] = field(default_factory=dict)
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
        notes=(
            "show_map takes List[OsmPOI] (pydantic) + POICategory (Literal "
            "type alias) — kept on the LLM surface; Task 2 adds a "
            "static_schema with the array-of-object param. Uses __user__; "
            "Task 2 removes the required_open_webui_version frontmatter line "
            "(AC-2)."
        ),
    ),
    "openui": ToolMeta(
        rung=0,
        output_kind_defaults=_ui_html("render_openui"),
        notes=(
            "Single method — MethodSpec.id is 'openui'. Uses __event_call__ "
            "for theme fetching — the deny-shim (assume_yes=False) returns "
            "{'action': False}; Task 2 verifies the tool tolerates it."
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
        notes="16 classifieds portals; store deferred past P1 (framework + career_tunisia exemplar only).",
    ),
    "tunisian_devoirs": ToolMeta(
        rung=3,
        notes="6 education sites; store deferred past P1.",
    ),
    "tunisian_islamic_tools": ToolMeta(
        rung=1,
        output_kind_defaults=_ui_html("get_prayer_times"),
        notes="get_prayer_times returns an HTML card string when rich_ui=True.",
    ),
    "tunisian_news": ToolMeta(
        rung=3,
        notes="~25 RSS/scraped sources; store deferred past P1.",
    ),
    "visuals_core": ToolMeta(
        rung=0,
        output_kind_defaults=_VISUALS_HTML,
        notes=(
            "All render_* methods are embed-capable (HTMLResponse when "
            "allow_external_cdn, else text) — declared ui-html. Task 2 "
            "removes the required_open_webui_version frontmatter line (AC-2)."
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
