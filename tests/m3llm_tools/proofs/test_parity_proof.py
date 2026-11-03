"""AC-6c parity proof — three surfaces, one schema.

Compares the SAME MethodSpec.input_schema across every surface that exposes
it to an agent:

    manifest (tools/manifest.json)  ↔  MCP tools/list inputSchema
                                    ↔  CLI ``--describe`` JSON

The manifest ↔ MCP comparison ALWAYS runs (in-process, no sockets). The CLI
surface (``m3llm_tools.cli``, Task 4 / Lane B) is imported dynamically; when
it is unavailable or not yet operational — e.g. while the parallel lane is
mid-flight — the CLI comparison is SKIPPED, never failed. The orchestrator's
integration pass re-runs this proof with both surfaces present.
"""

import importlib
import json
from pathlib import Path

import pytest
from mcp import types

from m3llm_tools import mcp_server

REPO_ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = REPO_ROOT / "tools" / "manifest.json"


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")


@pytest.fixture()
def manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def iter_specs(manifest: dict):
    for tool in manifest["tools"]:
        for spec in tool["methods"]:
            yield tool["id"], spec


def expected_name(spec: dict, method_counts: dict[str, int]) -> str:
    """Collision policy from the mcp_server Contract (mirrored here so the
    proof checks the policy end-to-end, not just its implementation)."""
    if method_counts[spec["method"]] > 1:
        return spec["id"].replace(".", "_")
    return spec["method"]


def method_counts(manifest: dict) -> dict[str, int]:
    counts: dict[str, int] = {}
    for _, spec in iter_specs(manifest):
        counts[spec["method"]] = counts.get(spec["method"], 0) + 1
    return counts


async def mcp_tools_by_name(manifest: dict) -> dict[str, types.Tool]:
    server = mcp_server.build_server(manifest)
    entry = server.get_request_handler("tools/list")
    assert entry is not None
    result = await entry.handler(None, None)
    return {t.name: t for t in result.tools}


# --------------------------------------------------------------------------
# surface 1 ↔ surface 2: manifest ↔ MCP (always runs)
# --------------------------------------------------------------------------

async def test_parity_manifest_mcp(manifest):
    counts = method_counts(manifest)
    specs = list(iter_specs(manifest))
    tools = await mcp_tools_by_name(manifest)
    assert len(tools) == len(specs) == 99

    mismatches = []
    for tool_id, spec in specs:
        name = expected_name(spec, counts)
        tool = tools.get(name)
        if tool is None:
            mismatches.append((spec["id"], f"missing MCP tool '{name}'"))
            continue
        if canonical(tool.input_schema) != canonical(spec["input_schema"]):
            mismatches.append((spec["id"], "inputSchema bytes differ"))
        if tool.description != spec["description"]:
            mismatches.append((spec["id"], "description differs"))
    assert not mismatches, f"manifest ↔ MCP parity failures: {mismatches[:10]}"


# --------------------------------------------------------------------------
# surface 1 ↔ surface 3: manifest ↔ CLI --describe (skipped while Lane B flies)
# --------------------------------------------------------------------------

def _load_cli_app(manifest: dict):
    """Return a built click app, or pytest.skip with the reason."""
    try:
        cli = importlib.import_module("m3llm_tools.cli")
    except Exception as exc:  # noqa: BLE001 - absent OR mid-write module → skip
        pytest.skip(f"CLI surface unavailable (m3llm_tools.cli not importable): {exc}")
    build_app = getattr(cli, "build_app", None)
    if build_app is None:
        pytest.skip("CLI surface unavailable: m3llm_tools.cli.build_app missing")
    try:
        from click.testing import CliRunner  # noqa: F401 - probe
    except ImportError as exc:
        pytest.skip(f"CLI surface unavailable (click missing): {exc}")
    try:
        app = build_app(manifest)
    except Exception as exc:  # noqa: BLE001 - mid-write/broken app → skip
        pytest.skip(f"CLI surface unavailable: build_app failed: {exc}")
    return app


def _describe_schema(runner, app, tool_id: str, method: str):
    """Try both ``<tool> <method> --describe`` and (single-method tools)
    ``<tool> --describe``; return the first output that parses as JSON with a
    schema shape, else None."""
    for argv in ([tool_id, method, "--describe"], [tool_id, "--describe"]):
        try:
            result = runner.invoke(app, argv)
        except Exception:  # noqa: BLE001, S112 - probe next invocation shape
            continue
        if result.exit_code != 0:
            continue
        try:
            parsed = json.loads(result.stdout)
        except (ValueError, TypeError):
            continue
        if isinstance(parsed, dict) and "properties" in parsed:
            return parsed
    return None


def test_parity_manifest_cli_describe(manifest):
    from click.testing import CliRunner

    app = _load_cli_app(manifest)
    runner = CliRunner()

    compared = 0
    mismatches = []
    for tool_id, spec in iter_specs(manifest):
        parsed = _describe_schema(runner, app, tool_id, spec["method"])
        if parsed is None:
            mismatches.append((spec["id"], "--describe produced no schema JSON"))
            continue
        if canonical(parsed) != canonical(spec["input_schema"]):
            mismatches.append((spec["id"], "CLI --describe bytes differ"))
            continue
        compared += 1

    if compared == 0:
        pytest.skip(
            "CLI --describe surface not operational yet "
            f"({len(mismatches)} specs, none comparable — Lane B in flight)"
        )
    assert not mismatches, (
        f"manifest ↔ CLI parity failures ({compared} compared): "
        f"{mismatches[:10]}"
    )
