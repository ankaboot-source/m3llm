"""m3llmctl — agent-native CLI over the tool manifest (Contract: cli.py).

Structure: root Group ``m3llmctl`` → one Group per tool id → one Command per
method (+ ``sync``/``search``/``sql`` when the tool has a Rung-3 store).
Single-method tools are also callable bare (``m3llmctl weather --location
Tunis``). Every method command carries the 11 global flags; stdout switches
to JSON automatically when piped (non-TTY); ``ToolError`` renders as
``to_dict()`` JSON on stderr with the typed exit code (0/2/3/4/5/7); click
usage errors exit 2.

``--describe`` on a method prints the canonical MethodSpec.input_schema JSON
(``json.dumps(..., sort_keys=True, indent=2, ensure_ascii=False)`` + newline)
— the byte-level parity surface shared with the MCP server (Lane E).
``--describe`` on a multi-method tool Group lists its methods (same shape as
``GenericToolAdapter.describe(None)``); on a single-method tool it prints the
method schema (the bare surface *is* the method).
"""

import asyncio
import dataclasses
import importlib
import json
import os
import sys
from pathlib import Path

import click

from m3llm_tools import __version__, registry
from m3llm_tools.exceptions import ExitCode, NotFoundError, ToolError, UsageError
from m3llm_tools.output import render, render_stderr
from m3llm_tools.registry import ToolResult

try:  # guarded store hook (Contract, Task 4): the CLI builds before Lane D lands
    from m3llm_tools.store import get_store
except ImportError:  # pragma: no cover - store framework always present since Task 5
    def get_store(tool_id):
        return None

#: the 11 global flags every method/store command carries (plan, Global Constraints)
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

#: click dest names of GLOBAL_FLAGS (same order) — the flag proof greps these
GLOBAL_DESTS = (
    "json",
    "select",
    "compact",
    "csv",
    "quiet",
    "dry_run",
    "stdin",
    "no_input",
    "yes",
    "no_cache",
    "no_color",
)

STORE_COMMANDS = ("sync", "search", "sql")

_RESERVED_PARAM_NAMES = frozenset(GLOBAL_DESTS) | {"describe", "help"}


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def canonical_json(payload) -> str:
    """Byte-stable JSON form shared with the manifest (parity surface)."""
    return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def _one_line(text: str) -> str:
    return " ".join((text or "").split())


def _stdout_is_tty() -> bool:
    try:
        return bool(sys.stdout.isatty())
    except Exception:  # noqa: BLE001 - exotic streams are never a TTY
        return False


def _stderr_is_tty() -> bool:
    try:
        return bool(sys.stderr.isatty())
    except Exception:  # noqa: BLE001
        return False


def _stdin_is_tty() -> bool:
    try:
        return bool(sys.stdin.isatty())
    except Exception:  # noqa: BLE001
        return False


def _prompt_value(flag: str, param_type):
    """TTY prompt for a missing required parameter (stderr; stdout stays clean)."""
    return click.prompt(f"Value for {flag}", type=param_type, show_default=False, err=True)


def _stash_opts(ctx: click.Context, params: dict) -> None:
    """Publish the global-flag values on the shared ctx.meta so the central
    ToolError handler can honor --no-color/--quiet even for parse errors."""
    ctx.meta["m3llm_opts"] = {name: params.get(name) for name in GLOBAL_DESTS}


def _emit_tool_error(exc: ToolError, ctx: click.Context | None = None) -> None:
    """ToolError → stderr JSON via to_dict() (plain text when --no-color on a
    TTY, per Contract)."""
    opts = (ctx.meta.get("m3llm_opts") if ctx is not None else None) or {}
    if opts.get("no_color") and _stderr_is_tty():
        lines = [f"error: {exc.message}"]
        if exc.offending:
            lines.append(f"offending: {exc.offending}")
        if exc.hint:
            lines.append(f"hint: {exc.hint}")
        click.echo("\n".join(lines), file=sys.stderr)
    else:
        click.echo(json.dumps(exc.to_dict(), ensure_ascii=False), file=sys.stderr)


def _note(params: dict, message: str) -> None:
    if not params.get("quiet"):
        click.echo(message, file=sys.stderr)


def _parse_select(value):
    if not value:
        return None
    keys = [part.strip() for part in str(value).split(",") if part.strip()]
    if not keys:
        raise UsageError(
            "--select needs a comma-separated key list",
            hint="example: --select title,url",
            offending="--select",
        )
    return keys


def _emit_result(result: ToolResult, params: dict) -> None:
    """Render a ToolResult through output.py honoring every global flag."""
    quiet = bool(params.get("quiet"))
    payload = render(
        result,
        json_mode=True if params.get("json") else None,
        compact=bool(params.get("compact")),
        select=_parse_select(params.get("select")),
        csv_mode=bool(params.get("csv")),
        quiet=quiet,
        color=not bool(params.get("no_color")),
        is_tty=_stdout_is_tty(),
    )
    click.echo(payload, nl=False)
    hint = render_stderr(result, quiet=quiet)
    if hint:
        click.echo(hint, file=sys.stderr, nl=False)


# --------------------------------------------------------------------------
# click plumbing: group/option classes
# --------------------------------------------------------------------------

class M3llmGroup(click.Group):
    """Group with the typed exit-code taxonomy: unknown tool/method →
    NotFoundError (exit 3); any ToolError → stderr JSON + its exit code."""

    def resolve_command(self, ctx, args):
        if args and not ctx.resilient_parsing:
            cmd_name = str(args[0])
            if not cmd_name.startswith("-") and self.get_command(ctx, cmd_name) is None:
                known = ", ".join(self.list_commands(ctx))
                raise NotFoundError(
                    f"unknown command '{cmd_name}'",
                    hint=f"known commands: {known}",
                    offending=cmd_name,
                )
        return super().resolve_command(ctx, args)

    def invoke(self, ctx):
        try:
            return super().invoke(ctx)
        except ToolError as exc:
            _emit_tool_error(exc, ctx)
            ctx.exit(int(exc.exit_code))


class JsonParamType(click.ParamType):
    """JSON-document values for object/array schema parameters."""

    name = "json"

    def convert(self, value, param, ctx):
        if not isinstance(value, str):
            return value
        try:
            return json.loads(value)
        except ValueError as exc:
            flag = param.opts[0] if param is not None and param.opts else "--param"
            raise UsageError(
                f"invalid JSON value for {flag}: {exc}",
                hint='pass a JSON document, e.g. \'{"key": "value"}\'',
                offending=flag,
            ) from None


class SchemaOption(click.Option):
    """Schema-derived option. click-level ``required`` stays False so the
    schema requirement can be resolved per Contract: ``--stdin`` fills the
    value in the callback, ``--no-input`` fails fast (exit 2 naming the
    flag), a TTY prompts via click, and a non-TTY errors (exit 2)."""

    def __init__(self, *args, schema_required: bool = False, **kwargs):
        self.schema_required = schema_required
        kwargs["required"] = False
        super().__init__(*args, **kwargs)

    def handle_parse_result(self, ctx, opts, args):
        # click >= 8.5 marks absent parser values with an UNSET sentinel (not
        # None), so "missing" == key absent from opts (or an empty multi-value).
        if self.schema_required and (
            self.name not in opts or self.value_is_missing(opts.get(self.name))
        ):
            # single-method tool group with a subcommand following: the named
            # method command enforces (or receives) the value instead
            defer = (
                isinstance(ctx.command, M3llmGroup)
                and ctx.command.invoke_without_command
                and args
            )
            flag = self.opts[0]
            if defer:
                pass
            elif opts.get("stdin"):
                pass  # the command callback reads the value from stdin
            elif opts.get("no_input"):
                raise UsageError(
                    f"missing required parameter {flag}",
                    hint="--no-input forbids prompting; pass the flag or pipe a value with --stdin",
                    offending=flag,
                )
            elif _stdin_is_tty():
                opts[self.name] = _prompt_value(flag, self.type)
            else:
                raise UsageError(
                    f"missing required parameter {flag}",
                    hint="pass the flag, pipe a value with --stdin, or run on a TTY to be prompted",
                    offending=flag,
                )
        return super().handle_parse_result(ctx, opts, args)


# --------------------------------------------------------------------------
# option factories
# --------------------------------------------------------------------------

def _global_flag_params() -> list[click.Option]:
    """Fresh instances of the 11 global flags (English one-line help)."""
    return [
        click.Option(["--json"], is_flag=True,
                     help="Force JSON output even when stdout is a TTY."),
        click.Option(["--select"], metavar="A,B",
                     help="Keep only these top-level keys (comma-separated)."),
        click.Option(["--compact"], is_flag=True,
                     help="Compact payload: drop null/empty and heavy keys, clip long strings."),
        click.Option(["--csv"], is_flag=True,
                     help="Render list-of-objects results as CSV."),
        click.Option(["--quiet"], is_flag=True,
                     help="Suppress stderr hints (truncation, dry-run notes)."),
        click.Option(["--dry-run"], is_flag=True,
                     help="Store sync: plan without writes; other commands: documented no-op."),
        click.Option(["--stdin"], is_flag=True,
                     help="Read the value of the single required string parameter from stdin."),
        click.Option(["--no-input"], is_flag=True,
                     help="Never prompt; exit 2 when a required parameter is missing."),
        click.Option(["--yes"], is_flag=True,
                     help="Assume yes for interactive confirmations (event_call shim)."),
        click.Option(["--no-cache"], is_flag=True,
                     help="Disable tool-side caching where supported (gardener weather TTL=0)."),
        click.Option(["--no-color"], is_flag=True,
                     help="Disable ANSI colors in tables and error output."),
    ]


def _click_type(prop: dict):
    if "enum" in prop:
        return click.Choice([str(v) for v in prop["enum"]])
    return {
        "string": click.STRING,
        "integer": click.INT,
        "number": click.FLOAT,
        "boolean": click.BOOL,
    }.get(prop.get("type"), JsonParamType())


def _metavar(prop: dict):
    if "enum" in prop:
        return None  # click.Choice renders [a|b|...] itself
    return {
        "string": "TEXT",
        "integer": "INT",
        "number": "FLOAT",
        "boolean": "BOOL",
    }.get(prop.get("type"), "JSON")


def _schema_options(schema: dict) -> list[click.Option]:
    """One option per input_schema property (sorted for deterministic help)."""
    props = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    options: list[click.Option] = []
    for pname in sorted(props):
        if pname in _RESERVED_PARAM_NAMES:
            raise UsageError(
                f"schema parameter '{pname}' collides with a reserved CLI flag name",
                hint="rename the tool parameter; global flag names are reserved",
                offending=pname,
            )
        prop = props[pname] or {}
        decls = [pname, f"--{pname}"]
        dashed = f"--{pname.replace('_', '-')}"
        if dashed not in decls:
            decls.append(dashed)
        default = prop.get("default")
        options.append(
            SchemaOption(
                decls,
                type=_click_type(prop),
                default=default,
                schema_required=pname in required,
                help=_one_line(prop.get("description")) or f"Parameter {pname}.",
                metavar=_metavar(prop),
                show_default=default not in (None, {}, []),
            )
        )
    return options


def _describe_option(help_text: str, payload_getter) -> click.Option:
    def callback(ctx, param, value):
        if not value or ctx.resilient_parsing:
            return value
        click.echo(canonical_json(payload_getter()), nl=False)
        ctx.exit(0)

    return click.Option(
        ["--describe"],
        is_flag=True,
        expose_value=False,
        is_eager=True,
        callback=callback,
        help=help_text,
    )


def _version_option() -> click.Option:
    def callback(ctx, param, value):
        if not value or ctx.resilient_parsing:
            return value
        click.echo(f"m3llmctl {__version__}")
        ctx.exit(0)

    return click.Option(
        ["--version"],
        is_flag=True,
        expose_value=False,
        is_eager=True,
        callback=callback,
        help="Show the version and exit.",
    )


# --------------------------------------------------------------------------
# method invocation
# --------------------------------------------------------------------------

def _stdin_arguments(schema: dict, params: dict) -> dict:
    """--stdin feeds the single required string parameter (Contract)."""
    required = list(schema.get("required") or [])
    props = schema.get("properties") or {}
    strings = [r for r in required if (props.get(r) or {}).get("type") == "string"]
    if len(required) != 1 or len(strings) != 1:
        raise UsageError(
            "--stdin requires exactly one required string parameter",
            hint=f"this method's required parameters: {', '.join(required) or '(none)'}",
            offending="--stdin",
        )
    name = strings[0]
    if params.get(name) is not None:
        raise UsageError(
            f"--stdin conflicts with an explicit --{name} value",
            hint="provide the value either way, not both",
            offending="--stdin",
        )
    data = sys.stdin.read()
    if not data:
        raise UsageError(
            "--stdin got empty input",
            hint=f"pipe a value for --{name}, e.g. `echo value | m3llmctl ... --stdin`",
            offending="--stdin",
        )
    return {name: data.rstrip("\r\n")}


def _assert_required_present(schema: dict, arguments: dict) -> None:
    for name in schema.get("required") or []:
        if arguments.get(name) is None:
            flag = f"--{name.replace('_', '-')}"
            raise UsageError(
                f"missing required parameter {flag}",
                hint="pass the flag, pipe a value with --stdin, or run on a TTY to be prompted",
                offending=flag,
            )


def _run_method(ctx: click.Context, tool_id: str, spec: dict, params: dict) -> int:
    schema = spec.get("input_schema") or {}
    method = spec["method"]
    _stash_opts(ctx, params)
    arguments: dict = {}
    for pname in schema.get("properties") or {}:
        value = params.get(pname)
        if value is not None:
            arguments[pname] = value
    if params.get("stdin"):
        arguments.update(_stdin_arguments(schema, params))
    _assert_required_present(schema, arguments)
    if params.get("no_cache"):
        # minimal wiring per Contract: gardener's WeatherCache honors TTL=0
        os.environ["M3LLM_GARDENER_CACHE_TTL"] = "0"
    if params.get("dry_run"):
        _note(
            params,
            f"--dry-run is a documented no-op for {tool_id}.{method}; "
            "it only affects store sync commands",
        )
    adapter = registry.get_adapter(tool_id)
    result = asyncio.run(
        adapter.invoke(method, arguments, assume_yes=bool(params.get("yes")))
    )
    _emit_result(result, params)
    return 0


def _make_method_callback(tool_id: str, spec: dict, *, single_group: bool = False):
    def callback(**params):
        ctx = click.get_current_context()
        if single_group and ctx.invoked_subcommand not in (None, "*"):
            return None  # a named method command handles the invocation
        return _run_method(ctx, tool_id, spec, params)

    return callback


def _tool_describe_payload(tool: dict) -> dict:
    """Tool-level describe — same shape as ``GenericToolAdapter.describe(None)``."""
    return {
        "tool": tool["id"],
        "description": tool.get("description", ""),
        "rung": tool.get("rung", 1),
        "has_store": bool(tool.get("has_store", False)),
        "methods": [
            {
                "id": m["id"],
                "method": m["method"],
                "description": m.get("description", ""),
                "output_kind": m.get("output_kind", "text"),
                "timeout_s": m.get("timeout_s", 60),
                "input_schema": m.get("input_schema", {}),
            }
            for m in tool.get("methods", [])
        ],
    }


# --------------------------------------------------------------------------
# store commands (guarded get_store hook)
# --------------------------------------------------------------------------

def _require_store(tool_id: str):
    store = get_store(tool_id)
    if store is None:
        raise NotFoundError(
            f"tool '{tool_id}' has no store",
            hint="store commands (sync/search/sql) exist for Rung-3 store tools",
            offending=tool_id,
        )
    return store


def _build_provider(store, tool_id: str, params: dict):
    name = params.get("provider") or "live"
    if name == "fixture":
        from m3llm_tools.store import FixtureProvider

        path = params.get("fixture")
        if not path:
            path = registry.repo_root() / "tests" / "fixtures" / f"{tool_id}_jobs.json"
        return FixtureProvider(Path(path))
    module = importlib.import_module(type(store).__module__)
    live_cls = getattr(module, "LiveProvider", None)
    if live_cls is None:
        raise UsageError(
            f"store '{tool_id}' has no LiveProvider",
            hint="use --provider fixture for offline syncs",
            offending="--provider",
        )
    boards = params.get("boards")
    boards = tuple(b.strip() for b in boards.split(",") if b.strip()) if boards else None
    try:
        return live_cls(
            store,
            keywords=params.get("keywords") or "",
            location=params.get("location") or "",
            max_pages=params.get("max_pages"),
            boards=boards,
        )
    except TypeError as exc:
        raise UsageError(
            f"LiveProvider for '{tool_id}' rejected the sync options: {exc}",
            hint="check the provider signature in the store module",
            offending="--provider",
        ) from exc


def _make_sync_callback(tool_id: str):
    def callback(**params):
        ctx = click.get_current_context()
        _stash_opts(ctx, params)
        store = _require_store(tool_id)
        provider = _build_provider(store, tool_id, params)
        dry_run = bool(params.get("dry_run"))
        report = store.sync(provider, dry_run=dry_run)
        data = {
            **dataclasses.asdict(report),
            "dry_run": dry_run,
            "provider": params.get("provider") or "live",
        }
        result = ToolResult(
            content=data,
            kind="json",
            meta={"tool": tool_id, "method": "sync", "status_events": []},
        )
        _emit_result(result, params)
        return 0

    return callback


def _parse_filters(pairs):
    filters: dict[str, str] = {}
    for pair in pairs or ():
        if "=" not in pair:
            raise UsageError(
                f"invalid --filter '{pair}'",
                hint="expected COL=VALUE, e.g. --filter board=tanitjobs",
                offending="--filter",
            )
        key, value = pair.split("=", 1)
        filters[key.strip()] = value.strip()
    return filters or None


def _make_search_callback(tool_id: str):
    def callback(**params):
        ctx = click.get_current_context()
        _stash_opts(ctx, params)
        store = _require_store(tool_id)
        rows = store.search(
            params.get("query") or "",
            limit=int(params.get("limit") or 20),
            offset=int(params.get("offset") or 0),
            filters=_parse_filters(params.get("filters")),
        )
        result = ToolResult(
            content=rows,
            kind="json",
            meta={"tool": tool_id, "method": "search", "status_events": []},
        )
        _emit_result(result, params)
        return 0

    return callback


def _make_sql_callback(tool_id: str):
    def callback(**params):
        ctx = click.get_current_context()
        _stash_opts(ctx, params)
        store = _require_store(tool_id)
        rows = store.sql(params.get("statement") or "")
        result = ToolResult(
            content=rows,
            kind="json",
            meta={"tool": tool_id, "method": "sql", "status_events": []},
        )
        _emit_result(result, params)
        return 0

    return callback


def _build_sync_command(tool_id: str) -> click.Command:
    cmd = click.Command(
        name="sync",
        callback=_make_sync_callback(tool_id),
        params=[
            click.Option(["--provider"], type=click.Choice(["live", "fixture"]),
                         default="live", show_default=True,
                         help="Row source: live scrapers (network) or a JSON fixture file."),
            click.Option(["--fixture"], type=click.Path(), default=None, metavar="PATH",
                         help="Fixture JSON path (default: tests/fixtures/<tool>_jobs.json)."),
            click.Option(["--keywords"], default="", metavar="TEXT",
                         help="Keywords passed to the live provider."),
            click.Option(["--location"], default="", metavar="TEXT",
                         help="Location passed to the live provider."),
            click.Option(["--max-pages"], type=click.INT, default=None, metavar="INT",
                         help="Per-board page cap for the live provider."),
            click.Option(["--boards"], default=None, metavar="A,B",
                         help="Comma-separated board subset for the live provider."),
            *_global_flag_params(),
        ],
        help="Sync the local store mirror (--dry-run plans without writes).",
    )
    cmd.m3llm_store = "sync"
    return cmd


def _build_search_command(tool_id: str) -> click.Command:
    cmd = click.Command(
        name="search",
        callback=_make_search_callback(tool_id),
        params=[
            click.Argument(["query"], required=False, default=""),
            click.Option(["--limit"], type=click.INT, default=20, show_default=True,
                         help="Maximum number of rows to return."),
            click.Option(["--offset"], type=click.INT, default=0, show_default=True,
                         help="Number of rows to skip."),
            click.Option(["filters", "--filter"], multiple=True, metavar="COL=VALUE",
                         help="Equality filter on a store column (repeatable)."),
            *_global_flag_params(),
        ],
        help="Full-text search the local store mirror (FTS5 MATCH query).",
    )
    cmd.m3llm_store = "search"
    return cmd


def _build_sql_command(tool_id: str) -> click.Command:
    cmd = click.Command(
        name="sql",
        callback=_make_sql_callback(tool_id),
        params=[
            click.Argument(["statement"], required=True),
            *_global_flag_params(),
        ],
        help="Run a read-only SELECT statement against the local store.",
    )
    cmd.m3llm_store = "sql"
    return cmd


# --------------------------------------------------------------------------
# app assembly
# --------------------------------------------------------------------------

def _build_method_command(tool_id: str, spec: dict) -> click.Command:
    schema = spec.get("input_schema") or {}
    cmd = click.Command(
        name=spec["method"],
        callback=_make_method_callback(tool_id, spec),
        params=[
            _describe_option("Print this method's JSON Schema and exit.", lambda: schema),
            *_global_flag_params(),
            *_schema_options(schema),
        ],
        help=_one_line(spec.get("description", "")) or f"Run {spec['id']}.",
    )
    cmd.m3llm_spec = spec
    return cmd


def _build_tool_group(tool: dict) -> M3llmGroup:
    tool_id = tool["id"]
    methods = tool.get("methods") or []
    help_text = _one_line(tool.get("description", "")) or f"Commands for {tool_id}."
    if len(methods) == 1:
        # single-method tool: the bare group IS the method surface
        spec = methods[0]
        schema = spec.get("input_schema") or {}
        group = M3llmGroup(
            name=tool_id,
            help=help_text,
            callback=_make_method_callback(tool_id, spec, single_group=True),
            params=[
                _describe_option("Print this method's JSON Schema and exit.", lambda: schema),
                *_global_flag_params(),
                *_schema_options(schema),
            ],
            invoke_without_command=True,
            no_args_is_help=False,
        )
        group.m3llm_single_spec = spec
    else:
        group = M3llmGroup(
            name=tool_id,
            help=help_text,
            params=[
                _describe_option(
                    "List this tool's methods with descriptions and schemas (JSON).",
                    lambda: _tool_describe_payload(tool),
                ),
            ],
        )
    for spec in methods:
        if spec["method"] in STORE_COMMANDS:
            raise UsageError(
                f"tool '{tool_id}' method '{spec['method']}' collides with a store command",
                hint="store tools cannot expose methods named sync/search/sql",
                offending=spec["method"],
            )
        group.add_command(_build_method_command(tool_id, spec))
    if tool.get("has_store") or get_store(tool_id) is not None:
        group.add_command(_build_sync_command(tool_id))
        group.add_command(_build_search_command(tool_id))
        group.add_command(_build_sql_command(tool_id))
    return group


def _load_manifest() -> dict:
    path = registry.repo_root() / "tools" / "manifest.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    from m3llm_tools.manifest import build_manifest

    return build_manifest()


def build_app(manifest: dict | None = None) -> click.Group:
    """Build the manifest-driven click app (Contract: cli.py)."""
    if manifest is None:
        manifest = _load_manifest()
    root = M3llmGroup(
        name="m3llmctl",
        help="Agent-native CLI for the m3llm tool suite (manifest-driven).",
        params=[_version_option()],
    )
    tools = sorted(manifest.get("tools") or [], key=lambda t: t["id"])
    for tool in tools:
        root.add_command(_build_tool_group(tool))
    return root


def main(argv: list[str] | None = None) -> int:
    """Console-script entry (``m3llmctl``): run the CLI, return the exit code."""
    try:
        app = build_app()
    except ToolError as exc:
        _emit_tool_error(exc)
        return int(exc.exit_code)
    try:
        rv = app.main(args=argv, prog_name="m3llmctl", standalone_mode=False)
    except click.exceptions.Exit as exc:  # defensive: click usually returns the code
        return int(exc.exit_code)
    except click.ClickException as exc:
        exc.show()
        return int(exc.exit_code)
    except click.Abort:
        click.echo("Aborted!", file=sys.stderr)
        return int(ExitCode.USAGE)
    except ToolError as exc:
        _emit_tool_error(exc)
        return int(exc.exit_code)
    if isinstance(rv, int):
        return rv
    return int(ExitCode.OK)


if __name__ == "__main__":
    raise SystemExit(main())
