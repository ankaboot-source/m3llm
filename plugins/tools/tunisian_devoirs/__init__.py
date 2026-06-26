"""
Tunisian Devoirs - OpenWebUI Plugin for Tunisian school devoirs/exams scraping.
"""

from .tunisian_devoirs import (
    Tools,
    Meta,
    LEVEL_MAP,
    SUBJECT_MAP,
    SUBJECT_TO_DEV_SLUG,
    LEVEL_TO_DEV_MAP,
    LEVEL_TO_DTN_MAP,
    LEVEL_TO_DTN_URL_MAP,
    LEVEL_TO_TC_MAP,
    RB_SECTION_MAP,
    SITES,
    SITE_CAPABILITIES,
)

__all__ = [
    "Tools",
    "Meta",
    "LEVEL_MAP",
    "SUBJECT_MAP",
    "SUBJECT_TO_DEV_SLUG",
    "LEVEL_TO_DEV_MAP",
    "LEVEL_TO_DTN_MAP",
    "LEVEL_TO_DTN_URL_MAP",
    "LEVEL_TO_TC_MAP",
    "RB_SECTION_MAP",
    "SITES",
    "SITE_CAPABILITIES",
]