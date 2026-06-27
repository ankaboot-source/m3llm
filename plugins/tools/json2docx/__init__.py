"""json2docx - reusable DOCX generator for m3llm plugins.

Generates DOCX files from structured JSON content using named templates
(resume, cover_letter, coverletter). Self-contained: templates are built
programmatically on first use and cached, so the plugin ships as pure
Python with no binary assets to manage during OpenWebUI sync.
"""

from .json2docx import Tools

__all__ = ["Tools"]