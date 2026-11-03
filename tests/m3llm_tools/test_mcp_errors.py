"""MCP error-taxonomy tests (Task 6).

Every ``ToolError`` class must surface as ``MCPError`` (mcp 2.x rename of
``McpError``) whose message carries ``[exit=N]`` and whose data dict is
exactly ``ToolError.to_dict()`` — the same 0/2/3/4/5/7 taxonomy the CLI uses.
In-process: the call handler is invoked directly.
"""

import pytest
from mcp import types
from mcp.shared.exceptions import MCPError

from m3llm_tools import mcp_server, registry
from m3llm_tools.exceptions import (
    AuthError,
    ExitCode,
    NotFoundError,
    RateLimitedError,
    ToolError,
    UpstreamError,
    UsageError,
)

# (error class, exit code, JSON-RPC code)
ERROR_CASES = [
    (UsageError, ExitCode.USAGE, types.INVALID_PARAMS),
    (NotFoundError, ExitCode.NOT_FOUND, types.INTERNAL_ERROR),
    (AuthError, ExitCode.AUTH, types.INTERNAL_ERROR),
    (UpstreamError, ExitCode.UPSTREAM, types.INTERNAL_ERROR),
    (RateLimitedError, ExitCode.RATE_LIMITED, types.INTERNAL_ERROR),
    (ToolError, ExitCode.UPSTREAM, types.INTERNAL_ERROR),  # base default
]


def demo_manifest() -> dict:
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
                    {
                        "id": "demo.text_method",
                        "tool": "demo",
                        "method": "text_method",
                        "description": "demo text_method",
                        "input_schema": {
                            "type": "object",
                            "properties": {},
                            "required": [],
                        },
                        "output_kind": "text",
                        "timeout_s": 60,
                    }
                ],
                "has_store": False,
            }
        ],
    }


class RaisingAdapter:
    def __init__(self, exc: Exception | None = None):
        self.exc = exc

    async def invoke(self, method, arguments, *, assume_yes=False, emitter=None):
        if self.exc is not None:
            raise self.exc
        raise AssertionError("test misconfigured: adapter should raise")


@pytest.fixture()
def server():
    return mcp_server.build_server(demo_manifest())


async def call(server, name: str, arguments: dict | None = None):
    entry = server.get_request_handler("tools/call")
    params = types.CallToolRequestParams(name=name, arguments=arguments or {})
    return await entry.handler(None, params)


@pytest.fixture()
def patch_adapter(monkeypatch):
    def _patch(exc: Exception | None):
        adapter = RaisingAdapter(exc)
        monkeypatch.setattr(registry, "get_adapter", lambda tool_id: adapter)
        return adapter

    return _patch


@pytest.mark.parametrize("cls,exit_code,rpc_code", ERROR_CASES)
async def test_tool_error_maps_to_mcp_error(server, patch_adapter, cls, exit_code, rpc_code):
    exc = cls("boom", hint="try X", offending="--flag")
    patch_adapter(exc)
    with pytest.raises(MCPError) as ei:
        await call(server, "text_method")
    err = ei.value
    assert err.message == f"[exit={int(exit_code)}] boom"
    assert str(err) == err.message
    assert err.data == exc.to_dict() == {
        "error": "boom",
        "hint": "try X",
        "offending": "--flag",
        "exit_code": int(exit_code),
    }
    assert err.code == rpc_code


async def test_unknown_mcp_tool_name_is_not_found(server, patch_adapter):
    patch_adapter(None)  # must never be reached
    with pytest.raises(MCPError) as ei:
        await call(server, "no_such_tool")
    err = ei.value
    assert err.message.startswith("[exit=3] ")
    assert "no_such_tool" in err.message
    assert err.data["exit_code"] == 3
    assert err.data["offending"] == "no_such_tool"


def test_to_mcp_error_is_reusable_mapping():
    exc = RateLimitedError("slow down", hint="retry later")
    err = mcp_server.to_mcp_error(exc)
    assert isinstance(err, MCPError)
    assert err.message == "[exit=7] slow down"
    assert err.data == exc.to_dict()


def test_taxonomy_identical_to_cli():
    """The MCP surface exposes exactly the CLI taxonomy: 2/3/4/5/7 (0 = OK is
    not an error), one exit code per ToolError class."""
    cli_codes = {int(c) for c in ExitCode} - {int(ExitCode.OK)}
    assert cli_codes == {2, 3, 4, 5, 7}
    mapped = {int(exit_code) for _, exit_code, _ in ERROR_CASES}
    assert mapped == cli_codes
