"""
Pytest configuration for SciSearch plugin tests
"""

import pytest
import sys
import os


def pytest_configure(config):
    """Configure pytest"""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "unit: mark test as unit test"
    )


@pytest.fixture
def sample_doi():
    """Sample DOI for testing"""
    return "10.1038/nature14539"


@pytest.fixture
def sample_arxiv_id():
    """Sample arXiv ID for testing"""
    return "arXiv:1706.03762"


@pytest.fixture
def sample_query():
    """Sample search query"""
    return "attention"


@pytest.fixture
def tools():
    """Create Tools instance"""
    from scisearch import Tools
    return Tools()


def pytest_collection_modifyitems(config, items):
    """Modify test collection"""
    for item in items:
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        else:
            item.add_marker(pytest.mark.unit)


@pytest.fixture(scope="session")
def scimesh_installed():
    """Session fixture to check scimesh installation"""
    import subprocess
    try:
        result = subprocess.run(
            ["scimesh", "--version"],
            capture_output=True,
            timeout=5
        )
        return result.returncode == 0
    except Exception:
        return False