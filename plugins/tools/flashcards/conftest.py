"""Pytest configuration for flashcards plugin tests."""

import pytest
import sys
import os

# Make the plugin directory importable as `flashcards`.
sys.path.insert(0, os.path.dirname(__file__))


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: mark test as integration test")
    config.addinivalue_line("markers", "unit: mark test as unit test")


@pytest.fixture
def tools():
    from flashcards import Tools
    return Tools()


@pytest.fixture
def sample_deck():
    return [
        {"id": "c1", "front": "Qu'est-ce qu'une fourchette ?", "back": "Attaque de deux pièces.", "hint": "Cavalier."},
        {"id": "c2", "front": "Qu'est-ce que le clouage ?", "back": "Pièce immobilisée.", "hint": "Fou."},
    ]


def pytest_collection_modifyitems(config, items):
    for item in items:
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        else:
            item.add_marker(pytest.mark.unit)
