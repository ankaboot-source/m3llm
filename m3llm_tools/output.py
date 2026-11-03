"""Agent-native output rendering (Contract: output.py).

One renderer shared by the CLI (Task 4) and any programmatic caller:
auto-JSON when stdout is not a TTY, rich tables on a TTY, ``--select`` /
``--compact`` / ``--csv`` transformations, bounded lists (MAX_ITEMS) with the
narrowing hint sent to the stderr channel, and UTF-8 (never ASCII-escaped)
payloads so Arabic/RTL content survives piping through ``jq``.
"""

import csv
import io
import json

from m3llm_tools.exceptions import UsageError
from m3llm_tools.registry import ToolResult

MAX_ITEMS = 50
COMPACT_STR_LIMIT = 200

# --compact always drops these keys (heavy, agent-irrelevant payloads)
COMPACT_EXCLUDED_KEYS = frozenset({"raw", "debug", "meta", "html", "content_raw"})


# --------------------------------------------------------------------------
# payload helpers
# --------------------------------------------------------------------------

def _payload(result: ToolResult):
    """Structured payload from a ToolResult. Tools often return JSON *strings*
    (kind text) — parse those so --select/--csv/bounding work uniformly."""
    content = result.content
    if isinstance(content, (dict, list)):
        return content
    if isinstance(content, str):
        head = content.strip()[:1]
        if head in ("{", "["):
            try:
                parsed = json.loads(content)
            except ValueError:
                return content
            if isinstance(parsed, (dict, list)):
                return parsed
    return content


def _bound(payload):
    """list > MAX_ITEMS → (first MAX_ITEMS, truncated_count)."""
    if isinstance(payload, list) and len(payload) > MAX_ITEMS:
        return payload[:MAX_ITEMS], len(payload) - MAX_ITEMS
    return payload, 0


def _select(payload, select: list[str]):
    keys = list(select)
    if isinstance(payload, dict):
        return {k: payload[k] for k in keys if k in payload}
    if isinstance(payload, list):
        return [_select(item, keys) if isinstance(item, dict) else item
                for item in payload]
    raise UsageError(
        "--select requires dict/list results",
        hint="drop --select for plain-text or HTML output",
        offending="--select",
    )


def _compact(value):
    """Drop null/empty values and COMPACT_EXCLUDED_KEYS; truncate long
    strings. High-gravity guarantee (TC-MIG-003): non-empty scalar depth-1
    keys are never dropped except the excluded set (0 and False are kept)."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in COMPACT_EXCLUDED_KEYS:
                continue
            compacted = _compact(item)
            if compacted is None:
                continue
            if isinstance(compacted, (str, list, dict, tuple)) and len(compacted) == 0:
                continue
            out[key] = compacted
        return out
    if isinstance(value, list):
        return [_compact(item) for item in value]
    if isinstance(value, str) and len(value) > COMPACT_STR_LIMIT:
        return value[:COMPACT_STR_LIMIT] + "…"
    return value


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _csv(payload) -> str:
    if isinstance(payload, dict):
        rows = [payload]
    elif isinstance(payload, list):
        rows = payload
    else:
        rows = None
    if rows is None:
        raise UsageError(
            "--csv requires dict/list results",
            hint="drop --csv for plain-text or HTML output",
            offending="--csv",
        )
    if any(not isinstance(row, dict) for row in rows):
        raise UsageError(
            "--csv requires a list of objects",
            offending="--csv",
        )
    keys = sorted({k for row in rows for k in row})
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf, fieldnames=keys, extrasaction="ignore", lineterminator="\n"
    )
    writer.writeheader()
    for row in rows:
        writer.writerow({k: _cell(row.get(k)) for k in keys})
    return buf.getvalue()


def _table(payload, color: bool) -> str:
    """TTY rendering: rich table for dict/list payloads."""
    from rich.console import Console
    from rich.table import Table

    console = Console(
        file=io.StringIO(), force_terminal=color, no_color=not color, width=120
    )
    rows = [payload] if isinstance(payload, dict) else list(payload)
    rows = [r for r in rows if isinstance(r, dict)]
    if not rows:
        console.print(_cell(payload))
        return console.file.getvalue()
    keys = sorted({k for row in rows for k in row})
    table = Table(show_lines=False)
    for key in keys:
        table.add_column(key, overflow="ellipsis")
    for row in rows:
        table.add_row(*[_cell(row.get(k))[:COMPACT_STR_LIMIT] for k in keys])
    console.print(table)
    return console.file.getvalue()


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------

def render(
    result: ToolResult,
    *,
    json_mode: bool | None = None,
    compact: bool = False,
    select: list[str] | None = None,
    csv_mode: bool = False,
    quiet: bool = False,  # accepted for caller symmetry; hints go via render_stderr
    color: bool = True,
    is_tty: bool = False,
) -> str:
    """Return the stdout payload for a ToolResult.

    Auto-JSON when ``json_mode is None and not is_tty``. TTY + structured
    payload → rich table. Applies --select/--compact and bounds lists to
    MAX_ITEMS (the narrowing hint goes through ``render_stderr``).
    """
    payload = _payload(result)
    json_out = (not is_tty) if json_mode is None else json_mode

    if select:
        payload = _select(payload, select)
    if compact:
        payload = _compact(payload)

    if csv_mode:
        payload, _ = _bound(payload)
        return _csv(payload)

    payload, _ = _bound(payload)

    if json_out:
        if isinstance(payload, (dict, list)):
            data = payload
        else:
            data = {"content": payload, "kind": result.kind}
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"

    if isinstance(payload, (dict, list)):
        return _table(payload, color)
    return str(payload) + "\n"


def render_stderr(result: ToolResult, *, truncated: int = 0, quiet: bool = False) -> str:
    """Return the stderr hint payload (empty string when there is nothing to
    hint or when --quiet). Bounding hint shape is pinned by the Contract:
    ``showing first 50 of N — narrow with filters or --select``."""
    if quiet:
        return ""
    if truncated <= 0:
        payload = _payload(result)
        if isinstance(payload, list) and len(payload) > MAX_ITEMS:
            truncated = len(payload) - MAX_ITEMS
    if truncated <= 0:
        return ""
    total = MAX_ITEMS + truncated
    return (
        f"showing first {MAX_ITEMS} of {total} — "
        "narrow with filters or --select\n"
    )
