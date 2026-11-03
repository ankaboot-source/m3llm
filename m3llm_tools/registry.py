"""Tool registry + generic adapter (Contract: registry.py).

Thin wrap-in-place adapters: ``load_tool_module`` imports
``plugins.tools.<id>.<id>``, ``GenericToolAdapter`` introspects the ``Tools``
class into a ``ToolSpec`` and invokes methods with OWUI dunders
(``__event_emitter__``/``__event_call__``/``__user__``) injected through
shims. Exceptions are mapped onto the typed exit-code taxonomy.
"""

import importlib
import inspect
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

from m3llm_tools.exceptions import (
    AuthError,
    NotFoundError,
    RateLimitedError,
    ToolError,
    UpstreamError,
    UsageError,
)
from m3llm_tools.manifest import ToolSpec, build_tool_spec
from m3llm_tools.settings import apply_valves

# OWUI-injected dunder params: never part of schemas, always provided by the
# adapter when (and only when) the method declares them.
DUNDER_PARAMS = ("__event_emitter__", "__event_call__", "__user__")


@dataclass
class ToolResult:
    content: str | dict | list  # ui-html → str of HTML; json → dict/list; text → str
    kind: str  # "text" | "json" | "ui-html"
    meta: dict = field(default_factory=dict)


class EventEmitterShim:
    """async __call__(dict) — collects OWUI status events into ``.events``."""

    def __init__(self) -> None:
        self.events: list[dict] = []

    async def __call__(self, event: dict) -> None:
        self.events.append(event)


async def event_call_shim(payload: dict) -> dict:
    """Auto-confirm shim for ``__event_call__`` (assume_yes=True)."""
    return {"action": True}


async def deny_call_shim(payload: dict) -> dict:
    """Refusing shim for ``__event_call__`` when assume_yes is NOT set."""
    return {"action": False}


def repo_root() -> Path:
    """Repo root (parent of ``m3llm_tools/``); ensures it is on sys.path so
    ``plugins.*`` namespace packages resolve without an install step."""
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root


def list_tool_ids() -> list[str]:
    """Sorted tool ids from adapters/overrides.py TOOL_META."""
    from m3llm_tools.adapters.overrides import TOOL_META

    return sorted(TOOL_META)


def load_tool_module(tool_id: str) -> ModuleType:
    """Import ``plugins.tools.<tool_id>.<tool_id>``."""
    known = list_tool_ids()
    if tool_id not in known:
        raise NotFoundError(
            f"unknown tool '{tool_id}'",
            hint=f"known tools: {', '.join(known)}",
            offending=tool_id,
        )
    repo_root()  # ensure sys.path
    return importlib.import_module(f"plugins.tools.{tool_id}.{tool_id}")


_adapters: dict[str, "GenericToolAdapter"] = {}


def clear_adapter_cache() -> None:
    """Drop cached adapters (tests monkeypatching env valves need fresh
    instances; production callers never need this)."""
    _adapters.clear()


def get_adapter(tool_id: str) -> "GenericToolAdapter":
    """Cached adapter lookup; NotFoundError for unknown tool ids."""
    if tool_id not in _adapters:
        _adapters[tool_id] = GenericToolAdapter(tool_id)
    return _adapters[tool_id]


# --------------------------------------------------------------------------
# exception mapping
# --------------------------------------------------------------------------

_RATE_LIMIT_RE = re.compile(r"\b429\b|too many requests|rate.?limit", re.IGNORECASE)
_AUTH_RE = re.compile(r"\b40[13]\b|unauthoriz|forbidden", re.IGNORECASE)


def _is_network_error(exc: BaseException) -> bool:
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return True
    for modname, attr in (
        ("requests.exceptions", "RequestException"),
        ("httpx", "HTTPError"),
        ("curl_cffi.requests.errors", "RequestsError"),
    ):
        try:
            mod = importlib.import_module(modname)
        except ImportError:
            continue
        cls = getattr(mod, attr, None)
        if cls is not None and isinstance(exc, cls):
            return True
    return False


def _map_exception(exc: Exception, tool_id: str, method: str) -> ToolError:
    text = str(exc)
    context = f"{tool_id}.{method}"
    if _RATE_LIMIT_RE.search(text):
        return RateLimitedError(
            f"rate limited by upstream while calling {context}: {text}",
            hint="retry later or lower the request rate",
        )
    if _AUTH_RE.search(text):
        return AuthError(
            f"upstream auth failed while calling {context}: {text}",
            hint="check the API key/credentials configured via M3LLM_* env valves",
        )
    if _is_network_error(exc):
        return UpstreamError(
            f"network error calling {context}: {type(exc).__name__}: {text}",
            hint="check connectivity and the upstream API status",
        )
    return UpstreamError(
        f"{type(exc).__name__} calling {context}: {text}",
        hint="upstream API failure — inspect the message and retry",
    )


# --------------------------------------------------------------------------
# result classification
# --------------------------------------------------------------------------

def _response_body_to_str(response) -> str:
    body = getattr(response, "body", b"")
    if isinstance(body, bytes):
        return body.decode("utf-8", errors="replace")
    return str(body)


def _is_html_string(text: str) -> bool:
    stripped = text.strip().lower()
    return stripped.startswith(("<html", "<!doctype"))


def _is_response(obj) -> bool:
    try:
        from starlette.responses import Response
    except ImportError:  # pragma: no cover - fastapi is a core dependency
        return False
    return isinstance(obj, Response)


def classify_result(
    raw, *, tool_id: str, method: str, status_events: list[dict]
) -> ToolResult:
    """Map a tool return value onto ToolResult per the Contract:
    Response → ui-html (decoded body); dict/list → json; HTML-looking str →
    ui-html; other str → text. Tuple returns (chitranj-style
    ``(HTMLResponse, dict)``) keep the HTML as content and the JSON half in
    ``meta['json_payload']``."""
    meta: dict = {
        "status_events": status_events,
        "tool": tool_id,
        "method": method,
    }
    if isinstance(raw, tuple):
        response = next((part for part in raw if _is_response(part)), None)
        if response is not None:
            rest = [part for part in raw if part is not response]
            if rest:
                meta["json_payload"] = rest[0] if len(rest) == 1 else rest
            return ToolResult(
                content=_response_body_to_str(response), kind="ui-html", meta=meta
            )
        raw = list(raw)
    if _is_response(raw):
        return ToolResult(content=_response_body_to_str(raw), kind="ui-html", meta=meta)
    if isinstance(raw, (dict, list)):
        return ToolResult(content=raw, kind="json", meta=meta)
    if isinstance(raw, str):
        if _is_html_string(raw):
            return ToolResult(content=raw, kind="ui-html", meta=meta)
        return ToolResult(content=raw, kind="text", meta=meta)
    # numbers/bools/None and anything exotic → text via str()
    return ToolResult(content=str(raw), kind="text", meta=meta)


# --------------------------------------------------------------------------
# generic adapter
# --------------------------------------------------------------------------

class GenericToolAdapter:
    """Thin introspection adapter around one ``plugins/tools/<id>`` module."""

    def __init__(self, tool_id: str):
        known = list_tool_ids()
        if tool_id not in known:
            raise NotFoundError(
                f"unknown tool '{tool_id}'",
                hint=f"known tools: {', '.join(known)}",
                offending=tool_id,
            )
        self.tool_id = tool_id
        self._module = load_tool_module(tool_id)
        self.spec: ToolSpec = build_tool_spec(tool_id, self._module)
        self._instance = None

    def instance(self):
        """``Tools()`` with Valves env-applied (cached)."""
        if self._instance is None:
            cls = self._module.Tools
            inst = cls()
            valves = getattr(inst, "valves", None)
            if valves is not None:
                apply_valves(self.tool_id, valves)
            self._instance = inst
        return self._instance

    def _find_spec(self, method: str):
        for ms in self.spec.methods:
            if ms.method == method or ms.id == method:
                return ms
        known = ", ".join(m.method for m in self.spec.methods)
        raise NotFoundError(
            f"tool '{self.tool_id}' has no method '{method}'",
            hint=f"known methods: {known}",
            offending=method,
        )

    def describe(self, method: str | None = None) -> dict:
        """Tool-level: methods + descriptions. Method-level: its JSON Schema
        (input_schema — the parity surface read by CLI ``--describe``)."""
        if method is None:
            return {
                "tool": self.tool_id,
                "description": self.spec.description,
                "rung": self.spec.rung,
                "has_store": self.spec.has_store,
                "methods": [
                    {
                        "id": m.id,
                        "method": m.method,
                        "description": m.description,
                        "output_kind": m.output_kind,
                        "timeout_s": m.timeout_s,
                        "input_schema": m.input_schema,
                    }
                    for m in self.spec.methods
                ],
            }
        return self._find_spec(method).input_schema

    async def invoke(
        self,
        method: str,
        arguments: dict,
        *,
        assume_yes: bool = False,
        emitter: EventEmitterShim | None = None,
    ) -> ToolResult:
        ms = self._find_spec(method)
        inst = self.instance()
        fn = getattr(inst, ms.method, None)
        if fn is None or not callable(fn):
            raise NotFoundError(
                f"method '{ms.method}' disappeared from tool '{self.tool_id}'",
                offending=ms.method,
            )
        params = inspect.signature(fn).parameters
        kwargs: dict = {}
        for key, value in (arguments or {}).items():
            if key in DUNDER_PARAMS:
                continue  # dunders are adapter-injected, never caller-supplied
            if key not in params:
                raise UsageError(
                    f"unexpected argument '{key}' for {self.tool_id}.{ms.method}",
                    hint=f"known arguments: "
                    f"{', '.join(p for p in params if not p.startswith('__'))}",
                    offending=key,
                )
            kwargs[key] = value
        if emitter is None:
            emitter = EventEmitterShim()
        if "__event_emitter__" in params:
            kwargs["__event_emitter__"] = emitter
        if "__event_call__" in params:
            kwargs["__event_call__"] = event_call_shim if assume_yes else deny_call_shim
        if "__user__" in params:
            kwargs["__user__"] = {}
        try:
            if inspect.iscoroutinefunction(fn):
                raw = await fn(**kwargs)
            else:
                raw = fn(**kwargs)
                if inspect.isawaitable(raw):
                    raw = await raw
        except ToolError:
            raise
        except ImportError as exc:
            raise UpstreamError(
                f"missing dependency for tool '{self.tool_id}': {exc}",
                hint="install it: pip install -e '.[tools,opt]'",
            ) from exc
        except Exception as exc:  # mapped onto the typed taxonomy below
            raise _map_exception(exc, self.tool_id, ms.method) from exc
        return classify_result(
            raw, tool_id=self.tool_id, method=ms.method, status_events=emitter.events
        )
