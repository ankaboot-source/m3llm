"""m3llm_tools — shared agent-native tool core for the LibreChat migration.

One core, two entrypoints: the ``m3llmctl`` CLI (Task 4) and the ``m3llm-mcp``
streamable-http server (Task 6), both driven by the deterministic manifest
built from ``plugins/tools/`` via thin generic adapters.

Zero ``open_webui`` imports in this package (AC-2/AC-3).
"""

__version__ = "0.1.0"
