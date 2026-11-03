"""Rung-3 store registry (issue #244, Task 5).

``STORE_TOOLS`` is the single source of truth consumed by ``manifest.py``'s
``has_store`` forward reference (guarded import) — per the plan, the constant
lives HERE instead of ``adapters/overrides.py`` to avoid write conflicts with
Lane A2. ``get_store(tool_id)`` returns a fresh store instance (construction
is cheap; the SQLite connection is lazy) or ``None`` when the tool has no
store.
"""

from __future__ import annotations

import importlib
from pathlib import Path

STORE_TOOLS: tuple[str, ...] = ("career_tunisia",)

# tool id → (module, class name); imported lazily so ``import
# m3llm_tools.stores`` never pulls plugin dependencies transitively.
_STORE_CLASSES: dict[str, tuple[str, str]] = {
    "career_tunisia": (
        "m3llm_tools.stores.career_tunisia",
        "CareerTunisiaStore",
    ),
}


def get_store_class(tool_id: str):
    """Store class registered for ``tool_id``, or None."""
    entry = _STORE_CLASSES.get(tool_id)
    if entry is None or tool_id not in STORE_TOOLS:
        return None
    module_name, class_name = entry
    return getattr(importlib.import_module(module_name), class_name)


def get_store(tool_id: str, db_path: Path | None = None):
    """Fresh store instance for ``tool_id`` (None when unregistered)."""
    cls = get_store_class(tool_id)
    if cls is None:
        return None
    return cls(db_path=db_path)


__all__ = ["STORE_TOOLS", "get_store", "get_store_class"]
