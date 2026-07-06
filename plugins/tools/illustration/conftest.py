"""
Pytest configuration for Illustration plugin tests
"""

import pytest


def pytest_configure(config):
    """Configure pytest"""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "unit: mark test as unit test"
    )
    config.addinivalue_line(
        "markers", "functional: mark test as functional test (real API calls verifying real images)"
    )


@pytest.fixture
def sample_keywords():
    """Sample keywords for testing"""
    return "working at desk"


@pytest.fixture
def sample_query_photo():
    """Sample photo query for testing"""
    return "sunset"


@pytest.fixture
def tools():
    """Create Tools instance"""
    from illustration import Tools
    return Tools()


def pytest_collection_modifyitems(config, items):
    """Modify test collection"""
    for item in items:
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        elif "functional" in item.nodeid:
            item.add_marker(pytest.mark.functional)
        else:
            item.add_marker(pytest.mark.unit)
