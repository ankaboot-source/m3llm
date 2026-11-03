"""Manifest single source of truth (Contract: manifest.py, AC-7).

``build_manifest`` introspects every configured tool module through the
registry loader and produces a deterministic dict; ``emit_manifest`` writes
``tools/manifest.json`` byte-identically (sorted keys, indent 2,
ensure_ascii=False, trailing newline, no timestamps).

Docstring parsing supports BOTH styles found in ``plugins/tools/``:
Sphinx (``:param name: desc`` — weather.py, openstreetmap.py, openui.py,
football_tunisia.py) and Google (``Args:`` blocks — scisearch.py,
flashcards.py, career_tunisia.py), including ``name (type): desc`` entries.
"""

import argparse
import contextlib
import dataclasses
import enum
import inspect
import json
import re
import sys
import textwrap
import types
import typing
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from m3llm_tools.exceptions import ExitCode, ToolError

OUTPUT_KINDS = ("text", "json", "ui-html")

SCHEMA_VERSION = 1

# Default per-method timeout when ToolMeta.timeouts has no override.
DEFAULT_TIMEOUT_S = 60


@dataclass(frozen=True)
class EnvVar:
    name: str
    required: bool = False
    description: str = ""


@dataclass(frozen=True)
class MethodSpec:
    id: str
    tool: str
    method: str
    description: str
    input_schema: dict  # JSON Schema draft-07 subset
    output_kind: str
    timeout_s: int


@dataclass(frozen=True)
class ToolSpec:
    id: str
    description: str
    rung: int
    source: str
    env: tuple[EnvVar, ...]
    methods: tuple[MethodSpec, ...]
    has_store: bool = False


# --------------------------------------------------------------------------
# docstring parsing
# --------------------------------------------------------------------------

_SPHINX_PARAM_RE = re.compile(r"^:param\s+(.+?)\s*:\s*(.*)$")
_GOOGLE_ENTRY_RE = re.compile(r"^(\w+)\s*(\([^)]*\))?\s*:\s*(.*)$")
_GOOGLE_ARGS_HEADERS = {"args:", "arguments:", "parameters:", "params:"}
_SECTION_STOP_HEADERS = {
    "returns:", "return:", "raises:", "raise:", "yields:", "yield:",
    "examples:", "example:", "note:", "notes:", "see also:", "attributes:",
    "warns:", "warnings:", "todo:", "references:",
} | _GOOGLE_ARGS_HEADERS


def _is_section_header(stripped: str) -> bool:
    low = stripped.lower()
    if low in _SECTION_STOP_HEADERS:
        return True
    # "Returns:" / "Args (advanced):" style headers
    head = low.split("(")[0].strip()
    return head in _SECTION_STOP_HEADERS


def _collapse(text: str) -> str:
    return " ".join(text.split())


def parse_docstring(doc: str | None) -> tuple[str, dict[str, str]]:
    """Return (first-paragraph description, {param_name: description}).

    Handles Sphinx ``:param x: desc`` and Google ``Args:`` sections;
    multi-line param descriptions are joined with single spaces.
    """
    if not doc or not doc.strip():
        return "", {}
    text = textwrap.dedent(doc).strip()
    lines = text.splitlines()

    # --- first paragraph → description ---
    desc_parts: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            break
        if stripped.startswith(":") or _is_section_header(stripped):
            break
        desc_parts.append(stripped)
    description = _collapse(" ".join(desc_parts))

    params: dict[str, str] = {}
    i, n = 0, len(lines)
    while i < n:
        raw = lines[i]
        stripped = raw.strip()

        m = _SPHINX_PARAM_RE.match(stripped)
        if m and stripped.startswith(":param"):
            # ":param name:" and ":param type name:" variants
            name = m.group(1).split()[-1]
            rest = m.group(2).strip()
            base_indent = len(raw) - len(raw.lstrip())
            i += 1
            while i < n:
                nxt = lines[i]
                ns = nxt.strip()
                if not ns:
                    break
                indent = len(nxt) - len(nxt.lstrip())
                if (
                    indent <= base_indent
                    or ns.startswith(":")
                    or _is_section_header(ns)
                ):
                    break
                rest += " " + ns
                i += 1
            params[name] = _collapse(rest)
            continue

        if stripped.lower() in _GOOGLE_ARGS_HEADERS or (
            _is_section_header(stripped)
            and stripped.lower().split("(")[0].strip() in _GOOGLE_ARGS_HEADERS
        ):
            header_indent = len(raw) - len(raw.lstrip())
            i += 1
            entry_indent: int | None = None
            while i < n:
                line = lines[i]
                ls = line.strip()
                if not ls:
                    i += 1
                    continue
                indent = len(line) - len(line.lstrip())
                if indent <= header_indent or ls.startswith(":") or (
                    _is_section_header(ls)
                    and (entry_indent is None or indent <= entry_indent)
                ):
                    break
                em = _GOOGLE_ENTRY_RE.match(ls)
                if em and (entry_indent is None or indent == entry_indent):
                    if entry_indent is None:
                        entry_indent = indent
                    name = em.group(1)
                    rest = (em.group(3) or "").strip()
                    i += 1
                    while i < n:
                        cont = lines[i]
                        cs = cont.strip()
                        if not cs:
                            break
                        cindent = len(cont) - len(cont.lstrip())
                        if (
                            cindent <= indent
                            or _is_section_header(cs)
                            or cs.startswith(":")
                        ):
                            break
                        if _GOOGLE_ENTRY_RE.match(cs) and cindent == indent:
                            break
                        rest += " " + cs
                        i += 1
                    params[name] = _collapse(rest)
                else:
                    # continuation/unparseable line inside the section
                    i += 1
            continue

        i += 1
    return description, params


# --------------------------------------------------------------------------
# type hints → JSON Schema (draft-07 subset)
# --------------------------------------------------------------------------

def _unwrap_optional(annotation):
    origin = typing.get_origin(annotation)
    if origin is typing.Union or origin is types.UnionType:
        args = [a for a in typing.get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            return args[0]
    return annotation


def annotation_to_schema(annotation) -> dict:
    """Map a type hint to a JSON Schema fragment (Contract rules)."""
    if annotation is None or annotation is inspect.Parameter.empty:
        return {"type": "object"}
    ann = _unwrap_optional(annotation)
    if ann is str or ann == "str":
        return {"type": "string"}
    if ann is bool or ann == "bool":  # bool BEFORE int (bool <: int)
        return {"type": "boolean"}
    if ann is int or ann == "int":
        return {"type": "integer"}
    if ann is float or ann == "float":
        return {"type": "number"}
    origin = typing.get_origin(ann)
    if origin is typing.Literal:
        values = list(typing.get_args(ann))
        if all(isinstance(v, str) for v in values):
            return {"type": "string", "enum": values}
        return {"enum": values}
    if isinstance(ann, type) and issubclass(ann, enum.Enum):
        values = [member.value for member in ann]
        if all(isinstance(v, str) for v in values):
            return {"type": "string", "enum": values}
        return {"enum": values}
    if origin in (list, set, tuple, frozenset):
        args = typing.get_args(ann)
        if args:
            return {"type": "array", "items": annotation_to_schema(args[0])}
        return {"type": "array"}
    if ann in (list, set, tuple, frozenset):
        return {"type": "array"}
    if origin is typing.Union:
        args = [a for a in typing.get_args(ann) if a is not type(None)]
        if args:
            return annotation_to_schema(args[0])
        return {"type": "object"}
    # dict, dataclasses, pydantic models, unknown → object
    return {"type": "object"}


def _jsonable_default(value) -> bool:
    try:
        json.dumps(value)
        return True
    except (TypeError, ValueError):
        return False


def _safe_hints(fn) -> dict:
    try:
        return typing.get_type_hints(fn)
    except Exception:  # noqa: BLE001 - unresolvable forward refs must not kill the manifest
        return dict(getattr(fn, "__annotations__", {}))


# --------------------------------------------------------------------------
# ToolSpec building
# --------------------------------------------------------------------------

_FRONTMATTER_KEY_RE = re.compile(r"^[A-Za-z_][\w-]*:\s*(.*)$")


def _tool_description(module: ModuleType) -> str:
    """Tool description from the OWUI frontmatter (``description:`` key) or,
    failing that, the frontmatter ``title:`` (openstreetmap has no description
    key), or the first paragraph of the module docstring."""
    doc = (module.__doc__ or "").strip()
    if not doc:
        return ""
    lines = doc.splitlines()
    looks_like_frontmatter = bool(_FRONTMATTER_KEY_RE.match(lines[0].strip()))
    if looks_like_frontmatter:
        title = ""
        for line in lines:
            m = _FRONTMATTER_KEY_RE.match(line.strip())
            if not m:
                break
            key = line.strip().split(":", 1)[0]
            if key == "description":
                return m.group(1).strip()
            if key == "title" and not title:
                title = m.group(1).strip()
        if title:
            return title
    desc, _ = parse_docstring(doc)
    return desc


def _valves_class(cls, module: ModuleType):
    """Nested ``Tools.Valves`` first; gardener keeps Valves at module level."""
    valves = getattr(cls, "Valves", None)
    if isinstance(valves, type):
        return valves
    valves = getattr(module, "Valves", None)
    if isinstance(valves, type):
        return valves
    return None


def _tool_env(tool_id: str, cls, module: ModuleType) -> tuple[EnvVar, ...]:
    from m3llm_tools.settings import valve_env_name

    valves = _valves_class(cls, module)
    if valves is None:
        return ()
    fields_ = getattr(valves, "model_fields", None)
    env: list[EnvVar] = []
    if fields_:
        for name, f in fields_.items():
            env.append(
                EnvVar(
                    name=valve_env_name(tool_id, name),
                    required=False,
                    description=(f.description or ""),
                )
            )
    return tuple(env)


def public_method_names(cls, excluded: frozenset[str] | set[str]) -> list[str]:
    """Public methods of a Tools class: routines not starting with ``_`` and
    not in ``excluded`` (Valves/UserValves/Meta + per-tool exclusions),
    including async. Inspected at class level (no instantiation) so the
    manifest never triggers tool side effects."""
    names = []
    for name in dir(cls):
        if name.startswith("_") or name in excluded:
            continue
        with contextlib.suppress(Exception):
            # a descriptor that raises on access is not a callable method
            attr = getattr(cls, name)
            if inspect.isroutine(attr):
                names.append(name)
    return sorted(names)


def build_tool_spec(tool_id: str, module: ModuleType) -> ToolSpec:
    """Introspect ``module.Tools`` into a frozen ToolSpec (Contract rules:
    MethodSpec.id, dunders excluded, required = no-default params)."""
    from m3llm_tools.adapters.overrides import EXCLUDED_METHODS, TOOL_META, ToolMeta

    meta = TOOL_META.get(tool_id) or ToolMeta(rung=1, notes="unconfigured tool")
    cls = getattr(module, "Tools", None)
    if cls is None:
        raise ToolError(
            f"tool '{tool_id}' module has no Tools class",
            hint=f"check plugins/tools/{tool_id}/{tool_id}.py",
        )
    excluded = frozenset(EXCLUDED_METHODS) | frozenset(meta.exclude_methods)
    names = public_method_names(cls, excluded)
    single = len(names) == 1
    methods: list[MethodSpec] = []
    for name in names:
        fn = getattr(cls, name)
        doc = inspect.getdoc(fn) or ""
        description, param_docs = parse_docstring(doc)
        hints = _safe_hints(fn)
        signature = inspect.signature(fn)
        properties: dict = {}
        required: list[str] = []
        for pname, param in signature.parameters.items():
            if pname == "self" or pname.startswith("__"):
                continue  # dunders are injected by the adapter, never in schemas
            if param.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue
            schema = dict(annotation_to_schema(hints.get(pname, param.annotation)))
            pdesc = param_docs.get(pname)
            if pdesc:
                schema["description"] = pdesc
            if param.default is inspect.Parameter.empty:
                required.append(pname)
            elif _jsonable_default(param.default):
                schema["default"] = param.default
            properties[pname] = schema
        method_id = tool_id if single else f"{tool_id}.{name}"
        description = meta.descriptions.get(name) or description
        input_schema = {
            "type": "object",
            "properties": properties,
            "required": required,
        }
        output_kind = meta.output_kind_defaults.get(name, "text")
        timeout_s = meta.timeouts.get(name, DEFAULT_TIMEOUT_S)
        override = meta.static_schemas.get(name)
        if override:
            # per-method static override — applies even when the module
            # imports fine (e.g. openstreetmap.show_map's List[OsmPOI]
            # param, which the generic rules would flatten to object).
            method_id = override.get("id", method_id)
            description = override.get("description") or description
            input_schema = override.get("input_schema", input_schema)
            output_kind = override.get("output_kind", output_kind)
            timeout_s = override.get("timeout_s", timeout_s)
        methods.append(
            MethodSpec(
                id=method_id,
                tool=tool_id,
                method=name,
                description=description,
                input_schema=input_schema,
                output_kind=output_kind,
                timeout_s=timeout_s,
            )
        )
    return ToolSpec(
        id=tool_id,
        description=_tool_description(module),
        rung=meta.rung,
        source=f"plugins/tools/{tool_id}/{tool_id}.py",
        env=_tool_env(tool_id, cls, module),
        methods=tuple(methods),
    )


def static_tool_spec(tool_id: str) -> ToolSpec:
    """Build a ToolSpec purely from ``ToolMeta.static_schemas`` — no import
    of the tool module needed (used when the module fails to import)."""
    from m3llm_tools.adapters.overrides import TOOL_META, ToolMeta

    meta = TOOL_META.get(tool_id) or ToolMeta(rung=1)
    single = len(meta.static_schemas) == 1
    methods: list[MethodSpec] = []
    for name in sorted(meta.static_schemas):
        spec_dict = meta.static_schemas[name]
        methods.append(
            MethodSpec(
                id=spec_dict.get(
                    "id", tool_id if single else f"{tool_id}.{name}"
                ),
                tool=tool_id,
                method=spec_dict.get("method", name),
                description=spec_dict.get("description", ""),
                input_schema=spec_dict.get(
                    "input_schema",
                    {"type": "object", "properties": {}, "required": []},
                ),
                output_kind=spec_dict.get("output_kind", "text"),
                timeout_s=spec_dict.get("timeout_s", DEFAULT_TIMEOUT_S),
            )
        )
    return ToolSpec(
        id=tool_id,
        description=meta.notes or f"{tool_id} (static schema — module not importable)",
        rung=meta.rung,
        source=f"plugins/tools/{tool_id}/{tool_id}.py",
        env=(),
        methods=tuple(methods),
    )


# --------------------------------------------------------------------------
# manifest build / emit / check
# --------------------------------------------------------------------------

def build_manifest(repo_root: Path | None = None) -> dict:
    """Deterministic manifest over ALL configured tools.

    Imports every tool module via the registry loader; raises
    ``ToolError(UPSTREAM)`` on ImportError unless the tool has static schema
    overrides. ``has_store`` is a forward reference to Task 5's stores
    registry (``STORE_TOOLS``), falling back to () when absent.
    """
    from m3llm_tools import registry
    from m3llm_tools.adapters.overrides import TOOL_META

    try:  # has_store forward-reference (stores/ package lands in Task 5)
        from m3llm_tools.stores import STORE_TOOLS
    except ImportError:
        STORE_TOOLS = ()

    if repo_root is not None and str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    tools: list[dict] = []
    for tool_id in registry.list_tool_ids():
        meta = TOOL_META.get(tool_id)
        try:
            module = registry.load_tool_module(tool_id)
        except ImportError as exc:
            if meta is not None and meta.static_schemas:
                spec = static_tool_spec(tool_id)
            else:
                raise ToolError(
                    f"cannot import tool '{tool_id}': {exc}",
                    hint="install the missing dependency: pip install -e '.[tools,opt]'",
                ) from exc
        else:
            spec = build_tool_spec(tool_id, module)
        spec = dataclasses.replace(spec, has_store=tool_id in tuple(STORE_TOOLS))
        tools.append(dataclasses.asdict(spec))
    return {"schema_version": SCHEMA_VERSION, "tools": tools}


def manifest_bytes(manifest: dict) -> bytes:
    """Canonical byte form: sorted keys, indent 2, UTF-8, trailing newline."""
    return (
        json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")


def _default_manifest_path(repo_root: Path | None) -> Path:
    if repo_root is None:
        from m3llm_tools import registry

        repo_root = registry.repo_root()
    return Path(repo_root) / "tools" / "manifest.json"


def emit_manifest(path: Path | None = None, repo_root: Path | None = None) -> Path:
    target = Path(path) if path is not None else _default_manifest_path(repo_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(manifest_bytes(build_manifest(repo_root)))
    return target


def check_manifest(repo_root: Path | None = None) -> bool:
    """True iff the regenerated bytes equal the on-disk file bytes."""
    target = _default_manifest_path(repo_root)
    if not target.exists():
        return False
    return target.read_bytes() == manifest_bytes(build_manifest(repo_root))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m m3llm_tools.manifest",
        description="Build/emit/check the deterministic tool manifest.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 if tools/manifest.json differs from a fresh build",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="write the manifest to PATH instead of tools/manifest.json",
    )
    args = parser.parse_args(argv)
    try:
        if args.check:
            ok = check_manifest()
            if not ok:
                print(
                    "manifest drift detected — regenerate with "
                    "`python -m m3llm_tools.manifest`",
                    file=sys.stderr,
                )
                return 1
            return 0
        path = emit_manifest(path=args.out)
        print(str(path))
        return 0
    except ToolError as exc:
        print(json.dumps(exc.to_dict(), ensure_ascii=False), file=sys.stderr)
        return int(exc.exit_code) if exc.exit_code != ExitCode.OK else 1


if __name__ == "__main__":
    raise SystemExit(main())
