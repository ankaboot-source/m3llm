"""
Pytest configuration for Tunisian Devoirs plugin tests.
Adds the plugin directory to sys.path so `from tunisian_devoirs import ...` resolves.
"""

import sys
import os
import pytest

# Insert plugin dir on sys.path so tests can `from tunisian_devoirs import ...`
_PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
if _PLUGIN_DIR not in sys.path:
    sys.path.insert(0, _PLUGIN_DIR)


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: mark test as integration test (network)")
    config.addinivalue_line("markers", "unit: mark test as unit test (no network)")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        else:
            item.add_marker(pytest.mark.unit)


@pytest.fixture
def tools():
    """Create Tools instance."""
    from tunisian_devoirs import Tools
    return Tools()