"""MCP output-kind mapping tests (Task 6, TC-MIG-005).

A fake adapter (monkeypatched over ``registry.get_adapter``) returns
text / json / ui-html ``ToolResult``s; the call handler must map them onto
TextContent / structuredContent+TextContent / UIResource-or-EmbeddedResource.
BOTH ui-html paths are tested via monkeypatched importability of
``mcp_ui_server``. In-process, no sockets, no network.
"""

import json
import sys

import pytest
from mcp import types

from m3llm_tools import mcp_server, registry
from m3llm_tools.registry import EventEmitterShim, ToolResult

try:  # primary ui-html path (installed via the ``opt`` extra)
    import mcp_ui_server as _mcp_ui_server
except ImportError:  # pragma: no cover - environment without the opt extra
    _mcp_ui_server = None

UI_HTML_MIME = "text/html;profile=mcp-app"


def demo_manifest() -> dict:
    def ms(method: str, kind: str) -> dict:
        return {
            "id": f"demo.{method}",
            "tool": "demo",
            "method": method,
            "description": f"demo {method}",
            "input_schema": {
                "type": "object",
                "properties": {"q": {"type": "string"}},
                "required": [],
            },
            "output_kind": kind,
            "timeout_s": 60,
        }

    return {
        "schema_version": 1,
        "tools": [
            {
                "id": "demo",
                "description": "demo tool",
                "rung": 1,
                "source": "plugins/tools/demo/demo.py",
                "env": [],
                "methods": [
                    ms("text_method", "text"),
                    ms("json_method", "json"),
                    ms("html_method", "ui-html"),
                    # declared ui-html, but runtime may return a text prompt
                    # (weather / islamic get_prayer_times shapes)
                    ms("declared_html_method", "ui-html"),
                ],
                "has_store": False,
            }
        ],
    }


class FakeAdapter:
    """Stand-in for GenericToolAdapter: returns a canned ToolResult (or raises)
    and records the invoke arguments + injected emitter."""

    def __init__(self):
        self.result: ToolResult | None = None
        self.exc: Exception | None = None
        self.calls: list[tuple[str, dict]] = []
        self.emitter = None

    async def invoke(
        self, method, arguments, *, assume_yes=False, emitter=None
    ) -> ToolResult:
        self.calls.append((method, dict(arguments or {})))
        self.emitter = emitter
        if self.exc is not None:
            raise self.exc
        assert self.result is not None
        return self.result


@pytest.fixture()
def fake(monkeypatch):
    adapter = FakeAdapter()
    monkeypatch.setattr(registry, "get_adapter", lambda tool_id: adapter)
    return adapter


@pytest.fixture()
def server():
    return mcp_server.build_server(demo_manifest())


async def call(server, name: str, arguments: dict | None = None):
    entry = server.get_request_handler("tools/call")
    assert entry is not None
    params = types.CallToolRequestParams(name=name, arguments=arguments or {})
    return await entry.handler(None, params)


# --------------------------------------------------------------------------
# text
# --------------------------------------------------------------------------

async def test_text_result_maps_to_text_content(server, fake):
    fake.result = ToolResult(content="hello world", kind="text")
    res = await call(server, "text_method", {"q": "x"})
    assert isinstance(res, types.CallToolResult)
    assert not res.is_error
    assert res.structured_content is None
    assert len(res.content) == 1
    block = res.content[0]
    assert isinstance(block, types.TextContent)
    assert block.type == "text"
    assert block.text == "hello world"
    assert fake.calls == [("text_method", {"q": "x"})]


async def test_declared_ui_html_but_runtime_text_maps_from_runtime_kind(server, fake):
    """Upstream note: declared output_kind is the surface label; the runtime
    ToolResult.kind decides the mapping (weather text prompt case)."""
    fake.result = ToolResult(content="It looks like rain — continue?", kind="text")
    res = await call(server, "declared_html_method")
    assert len(res.content) == 1
    assert isinstance(res.content[0], types.TextContent)
    assert res.content[0].text == "It looks like rain — continue?"
    assert res.structured_content is None


# --------------------------------------------------------------------------
# json
# --------------------------------------------------------------------------

async def test_json_dict_maps_to_structured_content_plus_text(server, fake):
    payload = {"a": 1, "b": [1, 2], "ar": "عربي"}
    fake.result = ToolResult(content=payload, kind="json")
    res = await call(server, "json_method")
    assert res.structured_content == payload
    assert len(res.content) == 1
    block = res.content[0]
    assert isinstance(block, types.TextContent)
    assert json.loads(block.text) == payload
    assert block.text == json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    assert "عربي" in block.text, "Arabic must not be ASCII-escaped"


async def test_json_list_wraps_structured_content(server, fake):
    payload = [{"x": 1}, {"x": 2}]
    fake.result = ToolResult(content=payload, kind="json")
    res = await call(server, "json_method")
    # structuredContent must be a JSON object → lists ride under "result"
    assert res.structured_content == {"result": payload}
    assert json.loads(res.content[0].text) == payload


# --------------------------------------------------------------------------
# ui-html — primary path (mcp_ui_server.UIResource)
# --------------------------------------------------------------------------

@pytest.mark.skipif(_mcp_ui_server is None, reason="mcp_ui_server not installed")
async def test_ui_html_primary_path_uses_ui_resource(server, fake):
    html = "<!doctype html><html><body><h1>سلام</h1></body></html>"
    fake.result = ToolResult(content=html, kind="ui-html")
    res = await call(server, "html_method")
    assert len(res.content) == 1
    block = res.content[0]
    assert isinstance(block, _mcp_ui_server.UIResource)
    assert isinstance(block, types.EmbeddedResource)
    assert block.type == "resource"
    assert block.resource.uri == "ui://demo.html_method"
    assert block.resource.mime_type == UI_HTML_MIME
    assert block.resource.text == html
    assert res.structured_content is None


@pytest.mark.skipif(_mcp_ui_server is None, reason="mcp_ui_server not installed")
async def test_ui_html_with_json_payload_dict_emits_structured_content(server, fake):
    """chitranj tuple shape: HTML → content, dict → meta['json_payload'] →
    structuredContent (upstream note for Task 6)."""
    html = "<html><body>board</body></html>"
    payload = {"fen": "start", "moves": ["e2e4"]}
    fake.result = ToolResult(
        content=html, kind="ui-html", meta={"json_payload": payload}
    )
    res = await call(server, "html_method")
    assert isinstance(res.content[0], _mcp_ui_server.UIResource)
    assert res.structured_content == payload


@pytest.mark.skipif(_mcp_ui_server is None, reason="mcp_ui_server not installed")
async def test_ui_html_with_json_payload_str_wraps_structured_content(server, fake):
    """openui tuple shape: json_payload is a str → wrapped as an object."""
    html = "<html><body>ui</body></html>"
    fake.result = ToolResult(
        content=html, kind="ui-html", meta={"json_payload": '{"theme": "dark"}'}
    )
    res = await call(server, "html_method")
    assert res.structured_content == {"result": '{"theme": "dark"}'}


# --------------------------------------------------------------------------
# ui-html — fallback path (EmbeddedResource), via monkeypatched importability
# --------------------------------------------------------------------------

async def test_ui_html_fallback_when_mcp_ui_server_unimportable(
    server, fake, monkeypatch
):
    html = "<html><body>fallback</body></html>"
    fake.result = ToolResult(content=html, kind="ui-html")
    # None in sys.modules halts the import → ImportError inside the handler
    monkeypatch.setitem(sys.modules, "mcp_ui_server", None)
    res = await call(server, "html_method")
    assert len(res.content) == 1
    block = res.content[0]
    assert type(block) is types.EmbeddedResource, "fallback must be the plain type"
    assert block.type == "resource"
    assert block.resource.uri == "ui://demo.html_method"
    assert block.resource.mime_type == UI_HTML_MIME
    assert block.resource.text == html


@pytest.mark.skipif(_mcp_ui_server is None, reason="mcp_ui_server not installed")
async def test_both_ui_html_paths_are_wire_identical(server, fake, monkeypatch):
    """TC-MIG-005: UIResource (subclass of EmbeddedResource) and the fallback
    serialize to the same wire shape."""
    html = "<html><body>wire</body></html>"
    fake.result = ToolResult(content=html, kind="ui-html")
    primary = await call(server, "html_method")
    monkeypatch.setitem(sys.modules, "mcp_ui_server", None)
    fallback = await call(server, "html_method")
    dump = lambda r: r.model_dump(by_alias=True, exclude_none=True)
    assert dump(primary) == dump(fallback)


# --------------------------------------------------------------------------
# emitter seam (status events ignored for now — P2.10 deferred)
# --------------------------------------------------------------------------

async def test_emitter_shim_is_passed_and_events_ignored(server, fake):
    fake.result = ToolResult(
        content="done",
        kind="text",
        meta={"status_events": [{"status": "started"}, {"status": "complete"}]},
    )
    res = await call(server, "text_method")
    assert isinstance(fake.emitter, EventEmitterShim)
    assert isinstance(res, types.CallToolResult)
    assert res.content[0].text == "done"
