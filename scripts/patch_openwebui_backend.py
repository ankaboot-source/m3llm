#!/usr/bin/env python3
"""
M3LLM back-compat patch for OpenWebUI backend.

Applies targeted patches to the cloned OpenWebUI source that cannot be
expressed as static file overrides under openweb-ui/. Currently patches:

  1. tools.py — emit a separate `embeds` event in the structured/native
     tool-calling path (Responses API), mirroring the legacy
     chat_completion_tools_handler behaviour. Without this, third-party
     clients that only listen for the `embeds` event (e.g. the Conduit
     mobile app) never receive Rich UI embeds (chess board, flashcards,
     openui components, etc.) when the model uses native tool calling.

Usage:
    python3 scripts/patch_openwebui_backend.py [SRC_DIR]

SRC_DIR defaults to /tmp/open-webui-src (the clone destination used by
scripts/build_openwebui.sh).

The script is IDEMPOTENT: re-running it on an already-patched tree is a
no-op. It exits non-zero if the anchor block cannot be found, which
usually means upstream refactored the code and the anchor needs updating.
"""

from __future__ import annotations

import sys
from pathlib import Path

DEFAULT_SRC = "/tmp/open-webui-src"

# ---------------------------------------------------------------------------
# Patch 1: tools.py — back-compat `embeds` event in structured tool path
# ---------------------------------------------------------------------------

TOOLS_REL = Path("backend/open_webui/utils/tools.py")

# Marker comment used both for idempotency detection and for grepping the
# patched tree.
TOOLS_MARKER = "# M3LLM back-compat: emit a separate 'embeds' event"

# The unique anchor: the `frontend_output = []` loop followed by the
# `chat:completion` event_emitter call. `frontend_output` appears only
# once in the entire tools.py file (v0.10.2), so this block is unique.
TOOLS_ANCHOR = """                    # Strip input_image parts (large base64 data URIs) from the
                    # output sent to the frontend — they're only for LLM consumption
                    # via convert_output_to_messages.
                    frontend_output = []
                    for item in output:
                        if item.get('type') == 'function_call_output':
                            parts = item.get('output', [])
                            if any(p.get('type') == 'input_image' for p in parts):
                                item = {**item, 'output': [p for p in parts if p.get('type') != 'input_image']}
                        frontend_output.append(item)

                    await event_emitter(
                        {
                            'type': 'chat:completion',
                            'data': {
                                'output': frontend_output,
                            },
                        }
                    )
"""

# The replacement: same anchor block + the back-compat embeds emission
# inserted BEFORE the `chat:completion` event.
TOOLS_REPLACEMENT = """                    # Strip input_image parts (large base64 data URIs) from the
                    # output sent to the frontend — they're only for LLM consumption
                    # via convert_output_to_messages.
                    frontend_output = []
                    for item in output:
                        if item.get('type') == 'function_call_output':
                            parts = item.get('output', [])
                            if any(p.get('type') == 'input_image' for p in parts):
                                item = {**item, 'output': [p for p in parts if p.get('type') != 'input_image']}
                        frontend_output.append(item)

                    # M3LLM back-compat: emit a separate 'embeds' event for
                    # clients that only listen for it (e.g. Conduit mobile app).
                    # The structured output path puts embeds inside
                    # function_call_output items, which the web frontend
                    # extracts, but third-party clients may not. This mirrors
                    # the legacy chat_completion_tools_handler behaviour
                    # (see lines ~1228-1236 in tools.py).
                    m3llm_all_embeds = []
                    for item in frontend_output:
                        if item.get('type') == 'function_call_output' and item.get('embeds'):
                            m3llm_all_embeds.extend(item['embeds'])
                    if m3llm_all_embeds:
                        await event_emitter(
                            {
                                'type': 'embeds',
                                'data': {
                                    'embeds': m3llm_all_embeds,
                                },
                            }
                        )

                    await event_emitter(
                        {
                            'type': 'chat:completion',
                            'data': {
                                'output': frontend_output,
                            },
                        }
                    )
"""


def patch_file(path: Path, marker: str, anchor: str, replacement: str, label: str) -> bool:
    """Apply a single anchor-based patch. Returns True if patched, False if skipped (already patched)."""
    content = path.read_text(encoding="utf-8")

    if marker in content:
        print(f"  [{label}] already patched, skipping.")
        return False

    if anchor not in content:
        print(f"  [{label}] ERROR: anchor block not found.", file=sys.stderr)
        print(
            "  Upstream may have refactored this code. Update the anchor in "
            "scripts/patch_openwebui_backend.py to match the new layout.",
            file=sys.stderr,
        )
        sys.exit(1)

    new_content = content.replace(anchor, replacement, 1)
    if new_content == content:
        print(f"  [{label}] ERROR: replacement made no change.", file=sys.stderr)
        sys.exit(1)

    path.write_text(new_content, encoding="utf-8")
    print(f"  [{label}] patched OK.")
    return True


def main(argv: list[str]) -> int:
    src = Path(argv[1]) if len(argv) > 1 else Path(DEFAULT_SRC)

    if not src.is_dir():
        print(f"ERROR: source directory not found: {src}", file=sys.stderr)
        return 2

    print(f"=== Applying M3LLM backend patches to {src} ===")

    tools_path = src / TOOLS_REL
    if not tools_path.is_file():
        print(f"ERROR: {tools_path} not found.", file=sys.stderr)
        return 2

    patch_file(tools_path, TOOLS_MARKER, TOOLS_ANCHOR, TOOLS_REPLACEMENT, "tools.py embeds back-compat")

    print("=== Done ===")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))