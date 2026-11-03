"""In-process MCP registration tests (Task 6, AC-6c surface 2).

Everything runs in-process: the low-level ``Server``'s handler callables are
invoked directly through ``Server.get_request_handler`` — no sockets, no
network, no tool-module imports (the manifest dict drives registration).
"""

import json
from pathlib import Path

import pytest
from mcp import types

from m3llm_tools import mcp_server

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "tools" / "manifest.json"


def canonical(value) -> bytes:
    """Canonical byte form used for the byte-equality assertions."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")


@pytest.fixture()
def manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@pytest.fixture()
def all_specs(manifest) -> list[dict]:
    return [m for t in manifest["tools"] for m in t["methods"]]


@pytest.fixture()
def server(manifest):
    return mcp_server.build_server(manifest)


@pytest.fixture(autouse=True)
def _restore_name_overrides():
    snapshot = dict(mcp_server.NAME_OVERRIDES)
    yield
    mcp_server.NAME_OVERRIDES.clear()
    mcp_server.NAME_OVERRIDES.update(snapshot)


async def list_tools(server) -> list[types.Tool]:
    entry = server.get_request_handler("tools/list")
    assert entry is not None, "tools/list handler not registered on the server"
    result = await entry.handler(None, None)
    assert isinstance(result, types.ListToolsResult)
    return list(result.tools)


def expected_name(spec: dict, all_specs: list[dict]) -> str:
    """Contract policy: name = spec.method unless the method name collides
    across tools, in which case name = spec.id with ``.`` → ``_``."""
    collisions = sum(1 for s in all_specs if s["method"] == spec["method"])
    if collisions > 1:
        return spec["id"].replace(".", "_")
    return spec["method"]


def synthetic_manifest() -> dict:
    """Two colliding method names (``run``, ``solo``) + one unique (``ping``);
    exercises the id rule for single- and multi-method tools."""

    def ms(tool: str, method: str, single: bool = False) -> dict:
        return {
            "id": tool if single else f"{tool}.{method}",
            "tool": tool,
            "method": method,
            "description": f"{tool} {method}",
            "input_schema": {"type": "object", "properties": {}, "required": []},
            "output_kind": "text",
            "timeout_s": 60,
        }

    def tool(tid: str, methods: list[dict]) -> dict:
        return {
            "id": tid,
            "description": tid,
            "rung": 1,
            "source": f"plugins/tools/{tid}/{tid}.py",
            "env": [],
            "methods": methods,
            "has_store": False,
        }

    return {
        "schema_version": 1,
        "tools": [
            tool("alpha", [ms("alpha", "run"), ms("alpha", "ping")]),
            tool("beta", [ms("beta", "run"), ms("beta", "solo")]),
            tool("solo2", [ms("solo2", "solo", single=True)]),
        ],
    }


# --------------------------------------------------------------------------
# shipped manifest (18 tools / 99 methods, zero collisions)
# --------------------------------------------------------------------------

def test_manifest_expectations(all_specs):
    """Guard the fixture itself: the shipped manifest is the Task-2 truth."""
    assert len(all_specs) == 99
    assert all(s["description"] for s in all_specs), "zero empty descriptions"


async def test_every_method_spec_registered(server, all_specs):
    tools = await list_tools(server)
    assert len(tools) == len(all_specs)
    names = [t.name for t in tools]
    assert len(set(names)) == len(names), "MCP tool names must be unique"
    assert set(names) == {expected_name(s, all_specs) for s in all_specs}


async def test_ids_descriptions_input_schemas_byte_equal(server, all_specs):
    tools = {t.name: t for t in await list_tools(server)}
    for spec in all_specs:
        tool = tools[expected_name(spec, all_specs)]
        assert tool.description == spec["description"], spec["id"]
        assert canonical(tool.input_schema) == canonical(spec["input_schema"]), (
            f"inputSchema for {spec['id']} is not byte-equal to the manifest"
        )


async def test_shipped_manifest_has_no_collisions(server, all_specs):
    """All 99 method names are unique across the 18 tools → every MCP tool
    name is the bare method name and NAME_OVERRIDES stays empty."""
    await list_tools(server)
    assert mcp_server.NAME_OVERRIDES == {}
    tools = await list_tools(server)
    assert {t.name for t in tools} == {s["method"] for s in all_specs}


async def test_list_tools_is_deterministic(manifest):
    first = await list_tools(mcp_server.build_server(manifest))
    second = await list_tools(mcp_server.build_server(manifest))
    dump = lambda tools: canonical(
        [t.model_dump(by_alias=True, exclude_none=True) for t in tools]
    )
    assert dump(first) == dump(second)


def test_server_identity_and_handlers(server):
    assert server.name == "m3llm-mcp"
    assert server.get_request_handler("tools/list") is not None
    assert server.get_request_handler("tools/call") is not None


# --------------------------------------------------------------------------
# collision policy (synthetic manifest)
# --------------------------------------------------------------------------

async def test_collision_policy_uses_spec_id():
    manifest = synthetic_manifest()
    specs = [m for t in manifest["tools"] for m in t["methods"]]
    tools = {t.name: t for t in await list_tools(mcp_server.build_server(manifest))}
    # unique method keeps its bare name
    assert "ping" in tools
    # colliding multi-method tools fall back to spec.id with "." → "_"
    assert set(tools) == {"alpha_run", "ping", "beta_run", "beta_solo", "solo2"}
    # single-method colliding tool: spec.id has no dot → bare tool id
    assert tools["solo2"].description == "solo2 solo"
    for spec in specs:
        name = expected_name(spec, specs)
        assert canonical(tools[name].input_schema) == canonical(spec["input_schema"])


async def test_collisions_recorded_in_name_overrides():
    manifest = synthetic_manifest()
    mcp_server.build_server(manifest)
    assert mcp_server.NAME_OVERRIDES == {
        "alpha.run": "alpha_run",
        "beta.run": "beta_run",
        "beta.solo": "beta_solo",
        "solo2": "solo2",
    }
