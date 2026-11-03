"""m3llm-mcp — MCP server surface of the m3llm_tools core (Task 6).

SDK note (mcp 2.3.0): v1's ``FastMCP`` was renamed to ``MCPServer`` and its
registration API *infers* each inputSchema from the Python signature, so it
cannot guarantee the byte-identical manifest parity the Contract requires.
This module therefore uses the low-level ``mcp.server.lowlevel.Server`` with
explicit ``on_list_tools`` / ``on_call_tool`` handlers, served over
streamable-http at ``/mcp`` (``server.streamable_http_app()`` + uvicorn).

Contract mapping:

* one MCP tool per MethodSpec; tool name = ``spec.method`` — on a name
  collision across tools, ``spec.id`` with ``.`` → ``_`` (collisions are
  recorded in ``NAME_OVERRIDES``); description and inputSchema are passed
  through byte-equal (AC-6c parity with the manifest and CLI ``--describe``).
* handler → ``registry.get_adapter(tool).invoke(method, arguments)``; the
  RUNTIME ``ToolResult.kind`` decides the mapping (the declared output_kind
  is only a surface label): text → ``TextContent``; json →
  ``structuredContent`` + compact ``TextContent``; ui-html →
  ``mcp_ui_server.UIResource`` when importable, else a plain
  ``EmbeddedResource`` (mimeType ``text/html;profile=mcp-app``). Tuple
  returns (chitranj/openui) additionally surface ``meta['json_payload']``
  as ``structuredContent``.
* ``ToolError`` → ``MCPError`` (mcp 2.x rename of ``McpError``) with message
  ``[exit=N] <message>`` and ``data = to_dict()`` — same 0/2/3/4/5/7
  taxonomy as the CLI.
* status events: the emitter shim is passed into ``invoke`` so the seam
  exists; events are ignored for now (P2.10 deferred).
"""

from __future__ import annotations

import argparse
import importlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp import types
from mcp.server.lowlevel import Server
from mcp.shared.exceptions import MCPError

from m3llm_tools import __version__, registry
from m3llm_tools.exceptions import ExitCode, NotFoundError, ToolError
from m3llm_tools.registry import EventEmitterShim, ToolResult

SERVER_NAME = "m3llm-mcp"
SERVER_VERSION = __version__
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8010
MCP_ENDPOINT = "/mcp"

# mcp-ui wire format for embedded rawHtml resources (both ui-html paths).
UI_HTML_MIME = "text/html;profile=mcp-app"
UI_URI_PREFIX = "ui://"

# Collision policy record: spec.id → chosen MCP tool name, for every spec
# whose method name collides across tools. The shipped 18-tool / 99-method
# manifest has NO collisions, so this stays empty in production; it is
# repopulated by ``build_registry`` on every build.
NAME_OVERRIDES: dict[str, str] = {}


@dataclass(frozen=True)
class McpToolEntry:
    """One registered MCP tool: manifest MethodSpec + resolved wire name."""

    name: str
    spec_id: str
    tool: str
    method: str
    description: str
    input_schema: dict


# --------------------------------------------------------------------------
# manifest → registry
# --------------------------------------------------------------------------

def default_manifest() -> dict:
    """Load ``tools/manifest.json`` (fast path — byte-identical to a fresh
    build per the CI drift gate); rebuild live when the file is absent."""
    path = Path(registry.repo_root()) / "tools" / "manifest.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    from m3llm_tools.manifest import build_manifest

    return build_manifest()


def iter_method_specs(manifest: dict):
    """Yield every MethodSpec dict (manifest tool order, already sorted)."""
    for tool in manifest.get("tools", []):
        yield from tool.get("methods", [])


def build_registry(manifest: dict) -> dict[str, McpToolEntry]:
    """MCP tool name → entry. Applies the collision policy (bare method name
    unless it collides across tools, then ``spec.id`` with ``.`` → ``_``) and
    records the applied overrides in ``NAME_OVERRIDES``."""
    specs = list(iter_method_specs(manifest))
    counts: dict[str, int] = {}
    for spec in specs:
        method = spec["method"]
        counts[method] = counts.get(method, 0) + 1

    NAME_OVERRIDES.clear()
    entries: dict[str, McpToolEntry] = {}
    for spec in specs:
        method = spec["method"]
        if counts[method] > 1:
            name = spec["id"].replace(".", "_")
            NAME_OVERRIDES[spec["id"]] = name
        else:
            name = method
        entries[name] = McpToolEntry(
            name=name,
            spec_id=spec["id"],
            tool=spec["tool"],
            method=method,
            description=spec.get("description", ""),
            input_schema=spec["input_schema"],
        )
    return entries


# --------------------------------------------------------------------------
# error mapping (taxonomy identical to the CLI: 0/2/3/4/5/7)
# --------------------------------------------------------------------------

def to_mcp_error(exc: ToolError) -> MCPError:
    """``ToolError`` → ``MCPError`` carrying ``[exit=N]`` + ``to_dict()``.

    JSON-RPC code: usage errors are the caller's fault (INVALID_PARAMS);
    everything else is reported as INTERNAL_ERROR with the precise exit code
    preserved in the message prefix and data payload.
    """
    rpc_code = (
        types.INVALID_PARAMS
        if exc.exit_code == ExitCode.USAGE
        else types.INTERNAL_ERROR
    )
    message = f"[exit={int(exc.exit_code)}] {exc.message}"
    return MCPError(rpc_code, message, exc.to_dict())


# --------------------------------------------------------------------------
# result mapping (runtime ToolResult.kind → CallToolResult)
# --------------------------------------------------------------------------

def _compact_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _as_structured(payload: Any) -> dict:
    """structuredContent must be a JSON object — non-dicts ride under
    ``result`` (the convention popularized by FastMCP structured output)."""
    if isinstance(payload, dict):
        return payload
    return {"result": payload}


def _ui_resource_cls():
    """``mcp_ui_server.UIResource`` when the package is importable, else
    None. Importability is probed at CALL time so tests can monkeypatch
    ``sys.modules`` to exercise the fallback path."""
    try:
        mod = importlib.import_module("mcp_ui_server")
    except ImportError:
        return None
    return getattr(mod, "UIResource", None)


def ui_html_block(html: str, uri: str):
    """Primary path: ``mcp_ui_server.UIResource`` (an ``EmbeddedResource``
    subclass). Fallback: a plain ``EmbeddedResource`` — identical wire shape,
    mimeType ``text/html;profile=mcp-app`` (TC-MIG-005)."""
    contents = types.TextResourceContents(uri=uri, mimeType=UI_HTML_MIME, text=html)
    cls = _ui_resource_cls()
    if cls is None:
        return types.EmbeddedResource(resource=contents)
    return cls(resource=contents)


def _as_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, (dict, list)):
        return _compact_json(content)
    return str(content)


def map_result(result: ToolResult, entry: McpToolEntry) -> types.CallToolResult:
    """Map a runtime ``ToolResult`` onto a ``CallToolResult`` by its RUNTIME
    kind (the declared output_kind is only a surface label — e.g. weather may
    answer with a text prompt, islamic prayer times with a JSON string)."""
    kind = result.kind
    if kind == "ui-html":
        block = ui_html_block(_as_text(result.content), f"{UI_URI_PREFIX}{entry.spec_id}")
        structured = None
        json_payload = (result.meta or {}).get("json_payload")
        if json_payload is not None:
            # tuple returns (chitranj ×9, openui): the JSON half rides along
            structured = _as_structured(json_payload)
        return types.CallToolResult(content=[block], structuredContent=structured)
    if kind == "json":
        payload = result.content
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=_compact_json(payload))],
            structuredContent=_as_structured(payload),
        )
    # text (and anything unexpected) → TextContent
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=_as_text(result.content))]
    )


# --------------------------------------------------------------------------
# protocol handlers
# --------------------------------------------------------------------------

def list_tools_result(entries: dict[str, McpToolEntry]) -> types.ListToolsResult:
    """inputSchema/description pass through byte-equal from the manifest."""
    return types.ListToolsResult(
        tools=[
            types.Tool(
                name=entry.name,
                description=entry.description,
                inputSchema=entry.input_schema,
            )
            for entry in entries.values()
        ]
    )


def make_list_tools_handler(entries: dict[str, McpToolEntry]):
    async def on_list_tools(ctx, params) -> types.ListToolsResult:
        return list_tools_result(entries)

    return on_list_tools


def make_call_tool_handler(entries: dict[str, McpToolEntry]):
    async def on_call_tool(ctx, params: types.CallToolRequestParams):
        entry = entries.get(params.name)
        if entry is None:
            raise to_mcp_error(
                NotFoundError(
                    f"unknown MCP tool '{params.name}'",
                    hint=(
                        f"{len(entries)} tools registered — "
                        "see tools/list for the available names"
                    ),
                    offending=params.name,
                )
            )
        adapter = registry.get_adapter(entry.tool)
        emitter = EventEmitterShim()  # seam exists; events ignored (P2.10)
        try:
            result = await adapter.invoke(
                entry.method, dict(params.arguments or {}), emitter=emitter
            )
        except ToolError as exc:
            raise to_mcp_error(exc) from exc
        return map_result(result, entry)

    return on_call_tool


# --------------------------------------------------------------------------
# server build + entrypoint
# --------------------------------------------------------------------------

def build_server(manifest: dict | None = None) -> Server:
    """Low-level MCP ``Server`` with every MethodSpec registered (Contract:
    ``build_server(manifest=None)``). Default manifest: ``tools/manifest.json``.
    """
    if manifest is None:
        manifest = default_manifest()
    entries = build_registry(manifest)
    return Server(
        SERVER_NAME,
        version=SERVER_VERSION,
        on_list_tools=make_list_tools_handler(entries),
        on_call_tool=make_call_tool_handler(entries),
    )


def main(argv: list[str] | None = None) -> None:
    """console_script ``m3llm-mcp``: streamable-http on ``:8010/mcp``.

    ``--help`` exits 0 without binding a port (argparse short-circuits before
    anything is imported or served).
    """
    parser = argparse.ArgumentParser(
        prog="m3llm-mcp",
        description=(
            "Serve the m3llm_tools manifest as an MCP server "
            f"(streamable-http, endpoint {MCP_ENDPOINT})."
        ),
    )
    parser.add_argument(
        "--host", default=DEFAULT_HOST, help="bind host (default: %(default)s)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help="bind port (default: %(default)s)",
    )
    parser.add_argument(
        "--version", action="version", version=f"{SERVER_NAME} {SERVER_VERSION}"
    )
    args = parser.parse_args(argv)

    server = build_server()
    app = server.streamable_http_app(
        streamable_http_path=MCP_ENDPOINT, host=args.host
    )
    import uvicorn  # lazy: --help never imports the server stack nor binds

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
