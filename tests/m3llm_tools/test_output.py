"""Contract tests for m3llm_tools.output (render / render_stderr)."""

import csv
import io
import json

import pytest

from m3llm_tools.exceptions import UsageError
from m3llm_tools.output import COMPACT_STR_LIMIT, MAX_ITEMS, render, render_stderr
from m3llm_tools.registry import ToolResult


def jr(result, **kw) -> object:
    """render() then json.loads — asserts stdout payload is valid JSON."""
    return json.loads(render(result, **kw))


PAPERS = [
    {"title": "Paper A", "year": 2024, "doi": "10.1/a"},
    {"title": "Paper B", "year": 2023, "doi": "10.1/b"},
]


# --------------------------------------------------------------------------
# auto-JSON / mode selection
# --------------------------------------------------------------------------

def test_auto_json_when_not_tty():
    out = render(ToolResult(PAPERS, "json"), is_tty=False)
    assert json.loads(out) == PAPERS


def test_json_mode_forced_on_tty():
    out = render(ToolResult(PAPERS, "json"), json_mode=True, is_tty=True)
    assert json.loads(out) == PAPERS


def test_tty_json_kind_renders_rich_table():
    out = render(ToolResult(PAPERS, "json"), is_tty=True)
    assert "title" in out and "Paper A" in out
    with pytest.raises(json.JSONDecodeError):
        json.loads(out)  # it is a table, not JSON


def test_tty_text_kind_renders_plain():
    out = render(ToolResult("hello world", "text"), is_tty=True)
    assert out.strip() == "hello world"


def test_ui_html_tty_passthrough():
    html = "<!DOCTYPE html><html><body>map</body></html>"
    out = render(ToolResult(html, "ui-html"), is_tty=True)
    assert out.strip() == html


def test_json_string_content_parsed_for_piping():
    """Tools like scisearch return JSON *strings* with kind text — piped
    output must still be structured JSON so `| jq` works."""
    result = ToolResult(json.dumps(PAPERS, ensure_ascii=False), "text")
    assert jr(result, is_tty=False) == PAPERS


def test_non_json_string_wrapped():
    result = ToolResult("plain message", "text")
    payload = jr(result, is_tty=False)
    assert payload["content"] == "plain message"
    assert payload["kind"] == "text"


def test_utf8_arabic_roundtrip():
    result = ToolResult({"title": "أخبار تونس — عاجل"}, "json")
    out = render(result, is_tty=False)
    assert "أخبار تونس" in out          # no ASCII \uXXXX escaping
    assert "\\u" not in out
    assert json.loads(out)["title"] == "أخبار تونس — عاجل"


# --------------------------------------------------------------------------
# --select
# --------------------------------------------------------------------------

def test_select_dict_keys():
    result = ToolResult({"a": 1, "b": 2, "c": 3}, "json")
    assert jr(result, is_tty=False, select=["a", "c"]) == {"a": 1, "c": 3}


def test_select_list_of_dicts_per_item():
    result = ToolResult(PAPERS, "json")
    out = jr(result, is_tty=False, select=["title"])
    assert out == [{"title": "Paper A"}, {"title": "Paper B"}]


def test_select_missing_key_ignored():
    result = ToolResult({"a": 1}, "json")
    assert jr(result, is_tty=False, select=["a", "zzz"]) == {"a": 1}


def test_select_on_scalar_is_usage_error():
    with pytest.raises(UsageError):
        render(ToolResult("plain", "text"), is_tty=False, select=["a"])


# --------------------------------------------------------------------------
# --compact
# --------------------------------------------------------------------------

def test_compact_drops_null_empty_and_excluded_keys():
    content = {
        "title": "keep me",
        "raw": "<html>...",
        "debug": {"x": 1},
        "meta": {"y": 2},
        "html": "<div/>",
        "content_raw": "zzz",
        "empty": "",
        "empty_list": [],
        "null": None,
    }
    out = jr(ToolResult(content, "json"), is_tty=False, compact=True)
    assert set(out) == {"title"}


def test_compact_high_gravity_keeps_nonempty_scalars():
    """TC-MIG-003: compact never drops non-empty scalar depth-1 keys
    except the excluded set."""
    content = {
        "zero": 0,
        "false": False,
        "title": "x",
        "raw": "dropped",
        "meta": "dropped",
        "none": None,
    }
    out = jr(ToolResult(content, "json"), is_tty=False, compact=True)
    assert out["zero"] == 0
    assert out["false"] is False
    assert out["title"] == "x"
    assert "raw" not in out and "meta" not in out and "none" not in out


def test_compact_truncates_long_strings():
    content = {"blob": "a" * (COMPACT_STR_LIMIT + 100)}
    out = jr(ToolResult(content, "json"), is_tty=False, compact=True)
    assert out["blob"] == "a" * COMPACT_STR_LIMIT + "…"


def test_compact_recurses_into_list_items():
    content = [{"a": 1, "raw": "x", "b": None}]
    out = jr(ToolResult(content, "json"), is_tty=False, compact=True)
    assert out == [{"a": 1}]


def test_compact_is_subset_of_full():
    content = {"a": 1, "raw": "x", "nested": {"b": 2, "debug": 3}}
    full = jr(ToolResult(content, "json"), is_tty=False)
    comp = jr(ToolResult(content, "json"), is_tty=False, compact=True)
    assert set(comp) <= set(full)
    assert set(comp["nested"]) <= set(full["nested"])


# --------------------------------------------------------------------------
# --csv
# --------------------------------------------------------------------------

def test_csv_list_of_dicts():
    rows = [
        {"title": "A", "year": 2024},
        {"title": "B", "doi": "10.1/b"},
    ]
    out = render(ToolResult(rows, "json"), csv_mode=True)
    parsed = list(csv.DictReader(io.StringIO(out)))
    header = next(iter(csv.reader(io.StringIO(out))))
    assert header == sorted({"title", "year", "doi"})
    assert parsed[0]["title"] == "A"
    assert parsed[1]["doi"] == "10.1/b"


def test_csv_nested_values_json_encoded():
    rows = [{"a": {"x": 1}}]
    out = render(ToolResult(rows, "json"), csv_mode=True)
    parsed = list(csv.DictReader(io.StringIO(out)))
    assert json.loads(parsed[0]["a"]) == {"x": 1}


def test_csv_on_scalar_is_usage_error():
    with pytest.raises(UsageError):
        render(ToolResult("plain", "text"), csv_mode=True)


# --------------------------------------------------------------------------
# bounded output (MAX_ITEMS) + stderr hint
# --------------------------------------------------------------------------

def test_bounded_list_truncated_to_max_items():
    big = [{"i": i} for i in range(MAX_ITEMS + 70)]
    out = jr(ToolResult(big, "json"), is_tty=False)
    assert len(out) == MAX_ITEMS
    assert out[0] == {"i": 0} and out[-1] == {"i": MAX_ITEMS - 1}


def test_stderr_hint_exact_shape():
    big = [{"i": i} for i in range(120)]
    hint = render_stderr(ToolResult(big, "json"))
    assert hint == "showing first 50 of 120 — narrow with filters or --select\n"


def test_stderr_hint_quiet():
    big = [{"i": i} for i in range(120)]
    assert render_stderr(ToolResult(big, "json"), quiet=True) == ""


def test_stderr_no_hint_when_under_bound():
    assert render_stderr(ToolResult(PAPERS, "json")) == ""


def test_stderr_explicit_truncated_count():
    hint = render_stderr(ToolResult("x", "text"), truncated=70)
    assert "showing first 50 of 120" in hint


def test_bounded_json_string_content():
    big = json.dumps([{"i": i} for i in range(MAX_ITEMS + 5)])
    out = jr(ToolResult(big, "text"), is_tty=False)
    assert len(out) == MAX_ITEMS
    hint = render_stderr(ToolResult(big, "text"))
    assert "of 55" in hint


# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

def test_constants_pinned():
    assert MAX_ITEMS == 50
    assert COMPACT_STR_LIMIT == 200
