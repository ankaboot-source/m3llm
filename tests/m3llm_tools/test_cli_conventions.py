"""CLI convention suite (Task 4, plan line ~302; TC-MIG-002/003/004, Review
Focus 1/3/4).

Every test runs through click's CliRunner against ``cli.build_app`` with
monkeypatched adapters (no network, no plugin imports for the synthetic
manifests). The real ``tools/manifest.json`` is used for describe-parity,
enum, and store (career_tunisia) tests — all offline.
"""

import csv
import io
import json
import os

import click
import pytest
from click.testing import CliRunner

from m3llm_tools import cli, registry
from m3llm_tools.exceptions import (
    AuthError,
    RateLimitedError,
    UpstreamError,
    UsageError,
)
from m3llm_tools.registry import ToolResult

GLOBAL_FLAGS = (
    "--json",
    "--select",
    "--compact",
    "--csv",
    "--quiet",
    "--dry-run",
    "--stdin",
    "--no-input",
    "--yes",
    "--no-cache",
    "--no-color",
)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def run(app, args, **kwargs):
    return CliRunner().invoke(app, args, catch_exceptions=False, **kwargs)


def check(res, expected_exit=0):
    assert res.exit_code == expected_exit, (
        f"exit {res.exit_code} != {expected_exit}\n"
        f"stdout: {res.output!r}\nstderr: {res.stderr!r}\nexc: {res.exception!r}"
    )
    return res


def err_json(res):
    return json.loads(res.stderr)


# --------------------------------------------------------------------------
# synthetic manifest (no plugin imports needed at build or invoke time)
# --------------------------------------------------------------------------

ECHO_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "description": "Text to echo back."},
    },
    "required": ["text"],
}
ROWS_SCHEMA = {"type": "object", "properties": {}, "required": []}
PICK_SCHEMA = {
    "type": "object",
    "properties": {
        "mode": {"type": "string", "enum": ["fast", "slow"], "default": "fast"},
    },
    "required": [],
}
PAIR_SCHEMA = {
    "type": "object",
    "properties": {"a": {"type": "string"}, "b": {"type": "string"}},
    "required": ["a", "b"],
}
OBJ_SCHEMA = {
    "type": "object",
    "properties": {
        "payload": {"type": "object"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "retries": {"type": "integer", "default": 3},
        "ratio": {"type": "number"},
        "deep": {"type": "boolean"},
    },
    "required": [],
}
RUN_SCHEMA = {
    "type": "object",
    "properties": {"name": {"type": "string", "default": None}},
    "required": [],
}


def method_dict(tool, method, schema, kind="text"):
    single = False  # synthetic demo tool is multi-method unless noted
    return {
        "id": tool if single else f"{tool}.{method}",
        "tool": tool,
        "method": method,
        "description": f"Test method {method} of {tool}.",
        "input_schema": schema,
        "output_kind": kind,
        "timeout_s": 60,
    }


def demo_tool():
    return {
        "id": "demo",
        "description": "Synthetic multi-method test tool.",
        "rung": 1,
        "source": "plugins/tools/demo/demo.py",
        "env": [],
        "methods": [
            method_dict("demo", "echo", ECHO_SCHEMA),
            method_dict("demo", "rows", ROWS_SCHEMA, kind="json"),
            method_dict("demo", "pick", PICK_SCHEMA),
            method_dict("demo", "pair", PAIR_SCHEMA),
            method_dict("demo", "obj", OBJ_SCHEMA),
        ],
        "has_store": False,
    }


def solo_tool():
    spec = method_dict("solo", "run", RUN_SCHEMA)
    spec["id"] = "solo"  # single-method rule: bare tool id
    return {
        "id": "solo",
        "description": "Synthetic single-method test tool.",
        "rung": 0,
        "source": "plugins/tools/solo/solo.py",
        "env": [],
        "methods": [spec],
        "has_store": False,
    }


def make_manifest(tools):
    return {"schema_version": 1, "tools": tools}


class FakeAdapter:
    def __init__(self, result=None, exc=None):
        self.result = result if result is not None else ToolResult("ok", "text")
        self.exc = exc
        self.calls = []
        self.env_snapshots = []

    def describe(self, method=None):  # pragma: no cover - CLI reads the manifest
        raise AssertionError("CLI describe must not touch adapters")

    async def invoke(self, method, arguments, *, assume_yes=False, emitter=None):
        self.calls.append(
            {
                "method": method,
                "arguments": dict(arguments),
                "assume_yes": assume_yes,
            }
        )
        self.env_snapshots.append(os.environ.get("M3LLM_GARDENER_CACHE_TTL"))
        if self.exc is not None:
            raise self.exc
        return self.result


@pytest.fixture()
def demo_app(monkeypatch):
    """Build the synthetic app with a monkeypatched registry adapter."""

    def build(result=None, exc=None, tools=None):
        adapter = FakeAdapter(result=result, exc=exc)
        monkeypatch.setattr(registry, "get_adapter", lambda tool_id: adapter)
        app = cli.build_app(
            manifest=make_manifest(
                tools if tools is not None else [demo_tool(), solo_tool()]
            )
        )
        return app, adapter

    return build


ROWS_RESULT = ToolResult(
    content=[{"a": 1, "b": 2}, {"a": 3, "b": 4}], kind="json"
)


# --------------------------------------------------------------------------
# output conventions: auto-JSON when piped, table on TTY, --json/--compact/
# --select/--csv/--quiet/--no-color
# --------------------------------------------------------------------------

def test_piped_output_is_json_by_default(demo_app):
    app, _ = demo_app(result=ROWS_RESULT)
    res = check(run(app, ["demo", "rows"]))
    assert json.loads(res.stdout) == [{"a": 1, "b": 2}, {"a": 3, "b": 4}]
    assert res.stderr == ""


def test_tty_renders_table(demo_app, monkeypatch):
    monkeypatch.setattr(cli, "_stdout_is_tty", lambda: True)
    app, _ = demo_app(result=ToolResult({"title": "hello", "n": 1}, "json"))
    res = check(run(app, ["demo", "rows"]))
    assert "hello" in res.stdout and "title" in res.stdout
    with pytest.raises(ValueError):
        json.loads(res.stdout)  # a rich table, not JSON


def test_json_flag_forces_json_on_tty(demo_app, monkeypatch):
    monkeypatch.setattr(cli, "_stdout_is_tty", lambda: True)
    app, _ = demo_app(result=ToolResult({"title": "hello"}, "json"))
    res = check(run(app, ["demo", "rows", "--json"]))
    assert json.loads(res.stdout) == {"title": "hello"}


def test_compact_is_subset_and_keeps_high_gravity(demo_app):
    # TC-MIG-003: compact ⊆ full; non-empty scalar depth-1 keys survive
    # (0 and False included); excluded/heavy keys dropped; long strings cut.
    content = {
        "title": "T",
        "count": 0,
        "flag": False,
        "raw": "R" * 10,
        "debug": {"x": 1},
        "meta": {"m": 1},
        "html": "<b>x</b>",
        "content_raw": "z",
        "empty": "",
        "none": None,
        "big": "x" * 300,
        "nested": {"keep": 1, "drop": None},
    }
    app, _ = demo_app(result=ToolResult(content, "json"))
    full = json.loads(check(run(app, ["demo", "rows"])).stdout)
    app, _ = demo_app(result=ToolResult(content, "json"))
    compact = json.loads(check(run(app, ["demo", "rows", "--compact"])).stdout)
    assert set(compact) <= set(full)
    assert compact["title"] == "T"
    assert compact["count"] == 0
    assert compact["flag"] is False
    for dropped in ("raw", "debug", "meta", "html", "content_raw", "empty", "none"):
        assert dropped not in compact
    assert compact["big"] == "x" * 200 + "…"
    assert compact["nested"] == {"keep": 1}


def test_select_keeps_only_listed_keys(demo_app):
    app, _ = demo_app(result=ROWS_RESULT)
    res = check(run(app, ["demo", "rows", "--select", "a"]))
    assert json.loads(res.stdout) == [{"a": 1}, {"a": 3}]


def test_select_on_text_result_is_usage_error(demo_app):
    app, _ = demo_app(result=ToolResult("plain text", "text"))
    res = check(run(app, ["demo", "rows", "--select", "a"]), expected_exit=2)
    err = err_json(res)
    assert err["exit_code"] == 2
    assert err["offending"] == "--select"


def test_csv_output(demo_app):
    app, _ = demo_app(result=ROWS_RESULT)
    res = check(run(app, ["demo", "rows", "--csv"]))
    parsed = list(csv.reader(io.StringIO(res.stdout)))
    assert parsed[0] == ["a", "b"]  # union of keys, sorted
    assert parsed[1:] == [["1", "2"], ["3", "4"]]


def test_quiet_suppresses_stderr_hint(demo_app):
    big = ToolResult([{"i": n} for n in range(60)], "json")
    app, _ = demo_app(result=big)
    res = check(run(app, ["demo", "rows"]))
    assert "showing first 50 of 60" in res.stderr
    app, _ = demo_app(result=big)
    res = check(run(app, ["demo", "rows", "--quiet"]))
    assert res.stderr == ""
    assert len(json.loads(res.stdout)) == 50


def test_no_color_disables_styled_error_output(demo_app, monkeypatch):
    # Contract: ToolError → stderr JSON, or plain text when --no-color on a TTY.
    exc = UpstreamError("boom calling demo.rows", hint="check the upstream")
    monkeypatch.setattr(cli, "_stderr_is_tty", lambda: True)
    app, _ = demo_app(exc=exc)
    plain = check(run(app, ["demo", "rows", "--no-color"]), expected_exit=5)
    assert plain.stderr.startswith("error: boom calling demo.rows")
    assert "hint: check the upstream" in plain.stderr
    with pytest.raises(ValueError):
        json.loads(plain.stderr)  # plain text, not JSON
    app, _ = demo_app(exc=exc)
    colored = check(run(app, ["demo", "rows"]), expected_exit=5)
    assert json.loads(colored.stderr)["exit_code"] == 5  # default stays JSON


def test_no_color_table_sanity(demo_app, monkeypatch):
    monkeypatch.setattr(cli, "_stdout_is_tty", lambda: True)
    app, _ = demo_app(result=ToolResult([{"title": "x", "n": 1}], "json"))
    plain = check(run(app, ["demo", "rows", "--no-color"]))
    assert "title" in plain.stdout and "\x1b[" not in plain.stdout


def test_runtime_kind_drives_rendering_not_declared(demo_app):
    # declared output_kind "text" (rows spec says json; use echo) but runtime
    # json dict → rendered as the JSON payload itself, not wrapped.
    app, _ = demo_app(result=ToolResult({"a": 1}, "json"))
    res = check(run(app, ["demo", "echo", "--text", "x"]))
    assert json.loads(res.stdout) == {"a": 1}
    # runtime ui-html → JSON wrapper keeps content + kind
    app, _ = demo_app(result=ToolResult("<html>hi</html>", "ui-html"))
    res = check(run(app, ["demo", "echo", "--text", "x"]))
    assert json.loads(res.stdout) == {"content": "<html>hi</html>", "kind": "ui-html"}


# --------------------------------------------------------------------------
# UTF-8 / bounded output (Review Focus 1 + 3)
# --------------------------------------------------------------------------

def test_piped_json_preserves_utf8(demo_app):
    # Review Focus 1: Arabic survives piping — raw UTF-8, no ASCII escaping.
    arabic = {"title": "أخبار تونس", "body": "مرحبا بالعالم — ïé \u2060"}
    app, _ = demo_app(result=ToolResult(arabic, "json"))
    res = check(run(app, ["demo", "rows"]))
    assert "أخبار تونس" in res.stdout
    assert "\\u" not in res.stdout
    assert json.loads(res.stdout) == arabic


def test_bounded_output_valid_json_and_hint(demo_app):
    # Review Focus 3: 60 items → 50 in valid JSON stdout, hint on stderr.
    big = ToolResult([{"i": n} for n in range(60)], "json")
    app, _ = demo_app(result=big)
    res = check(run(app, ["demo", "rows"]))
    data = json.loads(res.stdout)
    assert len(data) == 50 and data[0] == {"i": 0} and data[-1] == {"i": 49}
    assert "showing first 50 of 60 — narrow with filters or --select" in res.stderr


# --------------------------------------------------------------------------
# --stdin / --no-input / prompting / --yes / --dry-run / --no-cache
# --------------------------------------------------------------------------

def test_stdin_feeds_required_string_param(demo_app):
    app, adapter = demo_app()
    res = check(run(app, ["demo", "echo", "--stdin"], input="hello world\n"))
    assert adapter.calls[0]["arguments"]["text"] == "hello world"
    assert res.exit_code == 0


def test_stdin_conflict_with_explicit_value(demo_app):
    app, _ = demo_app()
    res = check(
        run(app, ["demo", "echo", "--stdin", "--text", "x"], input="y\n"),
        expected_exit=2,
    )
    assert err_json(res)["offending"] == "--stdin"


def test_stdin_requires_single_required_string(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["demo", "pair", "--stdin"], input="x\n"), expected_exit=2)
    err = err_json(res)
    assert err["offending"] == "--stdin"
    assert err["exit_code"] == 2


def test_stdin_empty_input_is_usage_error(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["demo", "echo", "--stdin"]), expected_exit=2)
    assert err_json(res)["offending"] == "--stdin"


def test_no_input_missing_required_exits_2_without_prompt(demo_app):
    app, adapter = demo_app()
    res = check(run(app, ["demo", "echo", "--no-input"]), expected_exit=2)
    err = err_json(res)
    assert err["exit_code"] == 2
    assert "--text" in err["offending"]
    assert "Value for" not in res.output  # no prompt happened
    assert adapter.calls == []


def test_missing_required_non_tty_exits_2(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["demo", "echo"]), expected_exit=2)
    assert "--text" in err_json(res)["offending"]


def test_missing_required_prompts_on_tty(demo_app, monkeypatch):
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    monkeypatch.setattr(cli, "_prompt_value", lambda flag, type_: "PROMPTED")
    app, adapter = demo_app()
    check(run(app, ["demo", "echo"]))
    assert adapter.calls[0]["arguments"]["text"] == "PROMPTED"


def test_yes_sets_assume_yes_on_invoke(demo_app):
    app, adapter = demo_app()
    check(run(app, ["demo", "rows", "--yes"]))
    assert adapter.calls[0]["assume_yes"] is True
    check(run(app, ["demo", "rows"]))
    assert adapter.calls[1]["assume_yes"] is False


def test_dry_run_is_documented_noop_on_methods(demo_app):
    app, adapter = demo_app(result=ROWS_RESULT)
    res = check(run(app, ["demo", "rows", "--dry-run"]))
    assert "--dry-run" in res.stderr and "no-op" in res.stderr
    assert len(adapter.calls) == 1  # still invoked — documented no-op
    assert json.loads(res.stdout) == [{"a": 1, "b": 2}, {"a": 3, "b": 4}]
    app, adapter = demo_app(result=ROWS_RESULT)
    res = check(run(app, ["demo", "rows", "--dry-run", "--quiet"]))
    assert res.stderr == ""


def test_no_cache_reaches_invoke_environment(demo_app, monkeypatch):
    monkeypatch.setenv("M3LLM_GARDENER_CACHE_TTL", "600")
    app, adapter = demo_app()
    check(run(app, ["demo", "rows"]))
    assert adapter.env_snapshots[0] == "600"
    check(run(app, ["demo", "rows", "--no-cache"]))
    assert adapter.env_snapshots[1] == "0"


# --------------------------------------------------------------------------
# exit-code taxonomy (TC-MIG-004) + Review Focus 4
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (UsageError("bad input", offending="--text"), 2),
        (AuthError("upstream said 401 forbidden"), 4),
        (
            UpstreamError(
                "network unreachable calling demo.rows",
                hint="check connectivity and the upstream API status",
            ),
            5,
        ),
        (RateLimitedError("429 too many requests", hint="retry later"), 7),
    ],
)
def test_exit_code_taxonomy(demo_app, exc, expected):
    app, _ = demo_app(exc=exc)
    res = check(run(app, ["demo", "rows"]), expected_exit=expected)
    err = err_json(res)
    assert err["exit_code"] == expected
    assert exc.message in err["error"]
    if exc.hint is not None:
        assert err["hint"] == exc.hint
        assert exc.hint in res.stderr  # actionable text reaches the agent
    if exc.offending is not None:
        assert err["offending"] == exc.offending


def test_unknown_tool_exits_3(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["nosuchtool"]), expected_exit=3)
    err = err_json(res)
    assert err["exit_code"] == 3 and err["offending"] == "nosuchtool"
    assert "demo" in err["hint"]


def test_unknown_method_exits_3(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["demo", "nosuchmethod"]), expected_exit=3)
    err = err_json(res)
    assert err["exit_code"] == 3 and err["offending"] == "nosuchmethod"
    assert "echo" in err["hint"]


def test_bad_enum_usage_error_names_flag(demo_app):
    # Review Focus 4 (synthetic); the real openstreetmap case is below.
    app, _ = demo_app()
    res = check(run(app, ["demo", "pick", "--mode", "nope"]), expected_exit=2)
    text = res.stderr + res.stdout
    assert "--mode" in text
    assert "fast" in text and "slow" in text


def test_bad_enum_real_openstreetmap():
    app = cli.build_app()  # real manifest; parse-time failure, no imports
    res = check(
        run(
            app,
            [
                "openstreetmap",
                "find_recreation_by_category_near_place",
                "--place", "Tunis",
                "--category", "nope",
                "--setting", "urban",
            ],
        ),
        expected_exit=2,
    )
    text = res.stderr + res.stdout
    assert "--category" in text and "swimming" in text


def test_bad_json_object_param_is_usage_error(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["demo", "obj", "--payload", "notjson"]), expected_exit=2)
    err = err_json(res)
    assert err["offending"] == "--payload" and err["exit_code"] == 2


def test_typed_params_reach_invoke(demo_app):
    app, adapter = demo_app()
    check(
        run(
            app,
            [
                "demo", "obj",
                "--payload", '{"k": 1}',
                "--tags", '["a", "b"]',
                "--retries", "7",
                "--ratio", "0.5",
                "--deep", "true",
            ],
        )
    )
    args = adapter.calls[0]["arguments"]
    assert args["payload"] == {"k": 1}
    assert args["tags"] == ["a", "b"]
    assert args["retries"] == 7
    assert args["ratio"] == 0.5
    assert args["deep"] is True


# --------------------------------------------------------------------------
# --describe parity + single-method bare invocation
# --------------------------------------------------------------------------

def test_describe_method_equals_manifest_schema(demo_app):
    app, adapter = demo_app()
    res = check(run(app, ["demo", "echo", "--describe"]))
    assert res.stdout == canonical(ECHO_SCHEMA)
    assert json.loads(res.stdout) == ECHO_SCHEMA
    assert adapter.calls == []


def test_describe_tool_lists_methods(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["demo", "--describe"]))
    payload = json.loads(res.stdout)
    assert payload["tool"] == "demo"
    assert {m["method"] for m in payload["methods"]} == {
        "echo", "rows", "pick", "pair", "obj",
    }
    by_name = {m["method"]: m for m in payload["methods"]}
    assert by_name["echo"]["input_schema"] == ECHO_SCHEMA
    assert by_name["echo"]["id"] == "demo.echo"


def test_describe_every_real_manifest_method_matches_bytes():
    manifest = json.loads(
        (registry.repo_root() / "tools" / "manifest.json").read_text(encoding="utf-8")
    )
    app = cli.build_app()
    runner = CliRunner()
    checked = 0
    for tool in manifest["tools"]:
        for spec in tool["methods"]:
            res = runner.invoke(
                app, [tool["id"], spec["method"], "--describe"],
                catch_exceptions=False,
            )
            assert res.exit_code == 0, (spec["id"], res.stdout, res.stderr)
            assert res.stdout == canonical(spec["input_schema"]), spec["id"]
            checked += 1
    assert checked == sum(len(t["methods"]) for t in manifest["tools"])


def test_single_method_tool_callable_bare(demo_app):
    app, adapter = demo_app()
    check(run(app, ["solo", "--name", "x"]))
    assert adapter.calls[0] == {
        "method": "run", "arguments": {"name": "x"}, "assume_yes": False,
    }
    check(run(app, ["solo", "run", "--name", "y"]))
    assert adapter.calls[1]["arguments"] == {"name": "y"}


def test_single_method_tool_bare_describe_is_method_schema(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["solo", "--describe"]))
    assert res.stdout == canonical(RUN_SCHEMA)


def test_single_method_real_tools_bare_describe():
    manifest = json.loads(
        (registry.repo_root() / "tools" / "manifest.json").read_text(encoding="utf-8")
    )
    singles = {
        t["id"]: t["methods"][0]
        for t in manifest["tools"]
        if len(t["methods"]) == 1
    }
    assert set(singles) == {"diagrams", "flashcards", "illustration", "openui", "weather"}
    app = cli.build_app()
    for tool_id, spec in singles.items():
        assert spec["id"] == tool_id
        res = run(app, [tool_id, "--describe"])
        check(res)
        assert res.stdout == canonical(spec["input_schema"])


# --------------------------------------------------------------------------
# root conventions
# --------------------------------------------------------------------------

def test_version_flag(demo_app):
    app, _ = demo_app()
    res = check(run(app, ["--version"]))
    assert "m3llmctl" in res.stdout and "0.1.0" in res.stdout


def test_global_flag_help_texts_are_one_line_english(demo_app):
    app, _ = demo_app()
    cmd = app.commands["demo"].commands["echo"]
    seen = set()
    for param in cmd.params:
        if isinstance(param, click.Option) and set(param.opts) & set(GLOBAL_FLAGS):
            seen.update(param.opts)
            assert param.help, f"{param.opts} has no help"
            assert "\n" not in param.help
            assert param.help.isascii()
    assert set(GLOBAL_FLAGS) <= seen


def test_every_method_command_carries_all_global_flags(demo_app):
    app, _ = demo_app()
    for group in app.commands.values():
        for cmd in group.commands.values():
            if getattr(cmd, "m3llm_spec", None) is None:
                continue
            opts = {o for p in cmd.params if isinstance(p, click.Option) for o in p.opts}
            assert set(GLOBAL_FLAGS) <= opts, cmd.name


# --------------------------------------------------------------------------
# store subcommands through the guarded get_store hook (career_tunisia live)
# --------------------------------------------------------------------------

@pytest.fixture()
def store_env(monkeypatch, tmp_path):
    monkeypatch.setenv("M3LLM_STORE_DIR", str(tmp_path))
    return tmp_path


def test_store_commands_only_for_store_tools(store_env):
    app = cli.build_app()
    assert {"sync", "search", "sql"} <= set(app.commands["career_tunisia"].commands)
    assert "sync" not in app.commands["weather"].commands
    assert "search" not in app.commands["scisearch"].commands


def test_store_sync_dry_run_fixture_writes_nothing(store_env):
    # Task 8 integration shape: `m3llmctl career_tunisia sync --dry-run
    # --provider fixture` (default fixture: tests/fixtures/<tool>_jobs.json).
    app = cli.build_app()
    res = check(run(app, ["career_tunisia", "sync", "--dry-run", "--provider", "fixture"]))
    data = json.loads(res.stdout)
    assert data["dry_run"] is True
    assert data["provider"] == "fixture"
    assert data["fetched"] == 12
    assert data["inserted"] == 12  # would-be inserts, nothing written
    res = check(run(app, ["career_tunisia", "sql", "SELECT COUNT(*) AS n FROM jobs"]))
    assert json.loads(res.stdout)[0]["n"] == 0


def test_store_sync_search_sql_roundtrip(store_env):
    app = cli.build_app()
    res = check(run(app, ["career_tunisia", "sync", "--provider", "fixture"]))
    data = json.loads(res.stdout)
    assert data["fetched"] == 12 and data["inserted"] == 12
    assert data["dry_run"] is False and data["cursor"]

    res = check(run(app, ["career_tunisia", "search", "développeur"]))
    rows = json.loads(res.stdout)
    assert rows and all("title" in r and "url" in r for r in rows)

    res = check(
        run(app, ["career_tunisia", "search", "", "--filter", "board=tanitjobs",
                  "--limit", "1"])
    )
    rows = json.loads(res.stdout)
    assert len(rows) == 1 and rows[0]["board"] == "tanitjobs"

    res = check(run(app, ["career_tunisia", "sql", "SELECT COUNT(*) AS n FROM jobs"]))
    assert json.loads(res.stdout)[0]["n"] == 12

    # incremental: second fixture sync inserts nothing new
    res = check(run(app, ["career_tunisia", "sync", "--provider", "fixture"]))
    data = json.loads(res.stdout)
    assert data["fetched"] == 0 and data["inserted"] == 0


def test_store_sql_write_guard_exits_2(store_env):
    app = cli.build_app()
    res = check(
        run(app, ["career_tunisia", "sql", "UPDATE jobs SET title = 'x'"]),
        expected_exit=2,
    )
    err = err_json(res)
    assert err["exit_code"] == 2 and "read-only" in err["error"]


def test_store_search_output_conventions(store_env):
    app = cli.build_app()
    check(run(app, ["career_tunisia", "sync", "--provider", "fixture"]))
    res = check(run(app, ["career_tunisia", "search", "", "--select", "title,board"]))
    rows = json.loads(res.stdout)
    assert rows and all(set(r) == {"title", "board"} for r in rows)
    res = check(run(app, ["career_tunisia", "search", "", "--csv", "--limit", "3"]))
    parsed = list(csv.reader(io.StringIO(res.stdout)))
    assert parsed[0] and len(parsed) == 4  # header + 3 rows


def test_store_missing_at_runtime_exits_3(monkeypatch, demo_app):
    # Guarded-hook semantics: manifest says has_store but get_store → None.
    monkeypatch.setattr(cli, "get_store", lambda tool_id: None)
    stored = demo_tool()
    stored["id"] = "withstore"
    stored["has_store"] = True
    for m in stored["methods"]:
        m["tool"] = "withstore"
        m["id"] = f"withstore.{m['method']}"
    app, _ = demo_app(tools=[stored])
    assert "sync" in app.commands["withstore"].commands
    res = check(run(app, ["withstore", "sync"]), expected_exit=3)
    assert err_json(res)["exit_code"] == 3


def test_store_sync_dry_run_flag_is_the_global_one(store_env):
    app = cli.build_app()
    sync_cmd = app.commands["career_tunisia"].commands["sync"]
    opts = {o for p in sync_cmd.params if isinstance(p, click.Option) for o in p.opts}
    assert set(GLOBAL_FLAGS) <= opts
    # no duplicate/second dry-run flag
    assert sum(1 for p in sync_cmd.params if "--dry-run" in p.opts) == 1
