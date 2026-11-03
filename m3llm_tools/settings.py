"""Environment-driven Valves injection (Contract: settings.py).

Naming: ``M3LLM_<TOOL>_<FIELD>`` (uppercased). A tool's own internal env
fallbacks (SUPABASE_URL etc.) remain untouched — this layer only *adds* the
M3LLM_-prefixed override on top of the Valves defaults.
"""

import dataclasses
import json
import os
import types
import typing

from m3llm_tools.exceptions import UsageError

_TRUTHY = {"1", "true", "yes", "on"}
_FALSY = {"0", "false", "no", "off"}


def valve_env_name(tool_id: str, field: str) -> str:
    """``valve_env_name("career_tunisia", "scrape_enabled")`` →
    ``"M3LLM_CAREER_TUNISIA_SCRAPE_ENABLED"``."""
    return "M3LLM_" + tool_id.upper() + "_" + field.upper()


def _fields_of(valves_obj) -> dict[str, typing.Any]:
    """Map field name → annotation for pydantic models and dataclasses."""
    model_fields = getattr(type(valves_obj), "model_fields", None)
    if model_fields:  # pydantic v2 BaseModel (class-level access: 2.11+)
        return {name: f.annotation for name, f in model_fields.items()}
    if dataclasses.is_dataclass(valves_obj):
        return {f.name: f.type for f in dataclasses.fields(valves_obj)}
    return {}


def _base_type(annotation) -> typing.Any:
    """Unwrap Optional[X]/Union[X, None]/X | None → X (None-tolerant)."""
    origin = typing.get_origin(annotation)
    if origin is typing.Union or origin is types.UnionType:
        args = [a for a in typing.get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            return args[0]
    return annotation


def _coerce(raw: str, annotation, env_name: str):
    ann = _base_type(annotation)
    if isinstance(ann, str):  # unresolved forward reference — best effort
        lowered = ann.lower()
        if "bool" in lowered:
            ann = bool
        elif "int" in lowered:
            ann = int
        elif "float" in lowered:
            ann = float
        elif "list" in lowered:
            ann = list
        else:
            ann = str
    if ann is bool:
        value = raw.strip().lower()
        if value in _TRUTHY:
            return True
        if value in _FALSY:
            return False
        raise UsageError(
            f"invalid boolean for {env_name}: {raw!r}",
            hint="use one of: true/false, 1/0, yes/no, on/off",
            offending=env_name,
        )
    if ann is int:
        try:
            return int(raw)
        except ValueError:
            raise UsageError(
                f"invalid integer for {env_name}: {raw!r}",
                offending=env_name,
            ) from None
    if ann is float:
        try:
            return float(raw)
        except ValueError:
            raise UsageError(
                f"invalid number for {env_name}: {raw!r}",
                offending=env_name,
            ) from None
    if ann is str or ann is typing.Any or ann is None:
        return raw
    # lists/dicts and everything else: JSON
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raise UsageError(
            f"invalid JSON value for {env_name}: {raw!r}",
            hint=f"{env_name} expects a JSON-encoded value (e.g. '[\"a\", \"b\"]')",
            offending=env_name,
        ) from None


def apply_valves(tool_id: str, valves_obj) -> None:
    """For each field of ``valves_obj``: if ``M3LLM_<TOOL>_<FIELD>`` is set in
    the environment, coerce (bool/int/float/str/json for lists) and assign."""
    for name, annotation in _fields_of(valves_obj).items():
        env_name = valve_env_name(tool_id, name)
        raw = os.environ.get(env_name)
        if raw is None:
            continue
        setattr(valves_obj, name, _coerce(raw, annotation, env_name))
