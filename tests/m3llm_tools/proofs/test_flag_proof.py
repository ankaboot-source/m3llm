"""AC-6a flag proof (Task 4, plan line ~303).

Introspects every click Command built by ``cli.build_app()`` from the real
manifest: all 11 global flags must be present on every method command (and on
the bare single-method group surface), and every global flag's dest must be
READ in ``cli.py``'s handling code — a flag that is declared but never
consumed (dead flag) fails the build.
"""

import inspect
import json
import re

import click
import pytest

from m3llm_tools import cli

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

# flag → dest, in the same order as GLOBAL_FLAGS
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


@pytest.fixture(scope="module")
def app():
    return cli.build_app()


@pytest.fixture(scope="module")
def manifest():
    path = cli.registry.repo_root() / "tools" / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


def option_names(cmd) -> set[str]:
    return {o for p in cmd.params if isinstance(p, click.Option) for o in p.opts}


def method_surfaces(app):
    """(label, command) for every method surface: each method Command plus
    the bare-invocation group of single-method tools."""
    surfaces = []
    for tool_name in sorted(app.commands):
        group = app.commands[tool_name]
        assert isinstance(group, click.Group), f"{tool_name} is not a Group"
        if getattr(group, "m3llm_single_spec", None) is not None:
            surfaces.append((f"{tool_name} (bare)", group))
        for cmd_name in sorted(group.commands):
            cmd = group.commands[cmd_name]
            if getattr(cmd, "m3llm_spec", None) is not None:
                surfaces.append((f"{tool_name} {cmd_name}", cmd))
    return surfaces


def test_all_global_flags_on_every_method_command(app):
    surfaces = method_surfaces(app)
    # 99 method commands + 5 single-method bare groups (diagrams, flashcards,
    # illustration, openui, weather) per tools/manifest.json.
    assert len(surfaces) == 104, [label for label, _ in surfaces]
    for label, cmd in surfaces:
        missing = set(GLOBAL_FLAGS) - option_names(cmd)
        assert not missing, f"{label} is missing global flags {sorted(missing)}"
        assert "--describe" in option_names(cmd), f"{label} lacks --describe"


def test_all_global_flags_on_store_commands(app):
    career = app.commands["career_tunisia"]
    for name in STORE_COMMANDS:
        assert name in career.commands, f"career_tunisia lacks store command {name}"
        missing = set(GLOBAL_FLAGS) - option_names(career.commands[name])
        assert not missing, f"store command {name} is missing {sorted(missing)}"
    # store commands exist ONLY on store tools
    for tool_name, group in app.commands.items():
        if tool_name == "career_tunisia":
            continue
        assert not (set(group.commands) & set(STORE_COMMANDS)), tool_name


def test_every_manifest_method_has_a_command_with_schema_options(app, manifest):
    count = 0
    for tool in manifest["tools"]:
        group = app.commands[tool["id"]]
        for spec in tool["methods"]:
            cmd = group.commands[spec["method"]]
            marker = getattr(cmd, "m3llm_spec", None)
            assert marker is not None and marker["id"] == spec["id"]
            param_names = {
                p.name for p in cmd.params if isinstance(p, click.Option)
            }
            props = set(spec["input_schema"].get("properties", {}))
            assert props <= param_names, f"{spec['id']} missing options"
            count += 1
            # single-method tools: bare group carries the same spec
            if len(tool["methods"]) == 1:
                assert getattr(group, "m3llm_single_spec", {}).get("id") == spec["id"]
                assert props <= option_dests(group)
    assert count == sum(len(t["methods"]) for t in manifest["tools"]) == 99


def option_dests(cmd) -> set[str]:
    return {p.name for p in cmd.params if isinstance(p, click.Option)}


def test_enum_params_map_to_click_choice(app, manifest):
    checked = 0
    for tool in manifest["tools"]:
        group = app.commands[tool["id"]]
        for spec in tool["methods"]:
            cmd = group.commands[spec["method"]]
            for pname, prop in spec["input_schema"].get("properties", {}).items():
                if "enum" not in prop:
                    continue
                param = next(p for p in cmd.params if p.name == pname)
                assert isinstance(param.type, click.Choice), (
                    f"{spec['id']} {pname} is not a click.Choice"
                )
                assert list(param.type.choices) == [str(v) for v in prop["enum"]]
                checked += 1
    assert checked > 0  # openstreetmap/visuals_core enums are in the manifest


def test_required_params_marked_schema_required(app, manifest):
    checked = 0
    for tool in manifest["tools"]:
        group = app.commands[tool["id"]]
        for spec in tool["methods"]:
            cmd = group.commands[spec["method"]]
            for pname in spec["input_schema"].get("required", []):
                param = next(p for p in cmd.params if p.name == pname)
                assert getattr(param, "schema_required", False) is True, (
                    f"{spec['id']} {pname} must be schema-required"
                )
                checked += 1
    assert checked > 0


def test_global_flag_dests_are_handled_not_dead():
    """Dead-flag gate: each global flag's dest must be READ from the parsed
    params/opts somewhere in cli.py's handling code (not just declared)."""
    source = inspect.getsource(cli)
    for flag, dest in zip(GLOBAL_FLAGS, GLOBAL_DESTS, strict=True):
        assert flag in source, f"{flag} is not declared in cli.py"
        pattern = rf'\b(?:params|opts|values)\.get\(\s*"{dest}"'
        assert re.search(pattern, source), (
            f"global flag {flag} (dest '{dest}') is never read in cli.py "
            "handling code — dead flag"
        )
