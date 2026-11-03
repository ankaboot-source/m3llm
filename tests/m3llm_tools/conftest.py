"""Shared fixtures for m3llm_tools tests.

Guarantees the repo root is on sys.path (so ``m3llm_tools`` and the
``plugins.tools.*`` namespace packages import even without the editable
install). asyncio_mode=auto comes from the root pytest.ini / pyproject.
"""

import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@pytest.fixture()
def repo_root() -> pathlib.Path:
    return REPO_ROOT


@pytest.fixture(autouse=True)
def _clear_adapter_cache():
    """Reset the registry adapter cache around every test.

    Adapters cache tool instances (with env-applied Valves); tests that
    monkeypatch environment variables must not see a stale instance.
    """
    from m3llm_tools import registry

    registry.clear_adapter_cache()
    yield
    registry.clear_adapter_cache()
