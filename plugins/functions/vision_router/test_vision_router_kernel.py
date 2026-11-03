# -*- coding: utf-8 -*-
"""Kernel tests for vision_router (issue #244 P1.2 / AC-3).

Table-driven, no network. Pins the pure kernel API and the shell's
delegation + underscore-alias compatibility.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest

from vision_router_kernel import has_image_content, maybe_rewrite_model


def _text_msg(role="user", text="hello"):
    return {"role": role, "content": text}


def _image_msg(role="user", text="décris cette image"):
    return {
        "role": role,
        "content": [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,abc"}},
        ],
    }


HAS_IMAGE_CASES = [
    ([], False),
    ([_text_msg()], False),
    ([{"role": "user", "content": [{"type": "text", "text": "hi"}]}], False),
    ([_image_msg()], True),
    # image nested in conversation history (not just the latest turn)
    ([_text_msg("assistant", "ok"), _image_msg("user", "et ça?")], True),
    # non-dict parts tolerated
    ([{"role": "user", "content": ["plain-string-part"]}], False),
    ([{"role": "user", "content": None}], False),
    ([{"role": "user"}], False),
]


@pytest.mark.parametrize("messages,expected", HAS_IMAGE_CASES)
def test_has_image_content_table(messages, expected):
    assert has_image_content(messages) is expected


def _body(model="m3llm", messages=None):
    return {"model": model, "messages": messages if messages is not None else [_image_msg()]}


REWRITE_CASES = [
    # (body, enabled, vision_model, expected_return, expected_model)
    (_body(), True, "m3llm-vision", True, "m3llm-vision"),
    (_body(messages=[_text_msg()]), True, "m3llm-vision", False, "m3llm"),
    (_body(model="m3llm-vision"), True, "m3llm-vision", False, "m3llm-vision"),
    (_body(), False, "m3llm-vision", False, "m3llm"),
]


@pytest.mark.parametrize(
    "body,enabled,vision_model,expected_return,expected_model", REWRITE_CASES
)
def test_maybe_rewrite_model_table(body, enabled, vision_model, expected_return, expected_model):
    assert maybe_rewrite_model(body, enabled=enabled, vision_model=vision_model) is expected_return
    assert body["model"] == expected_model


def test_rewrite_once_then_idempotent():
    body = _body()
    assert maybe_rewrite_model(body, enabled=True, vision_model="m3llm-vision") is True
    assert maybe_rewrite_model(body, enabled=True, vision_model="m3llm-vision") is False
    assert body["model"] == "m3llm-vision"


@pytest.mark.asyncio
async def test_shell_filter_inlet_delegates_to_kernel():
    from vision_router import Filter

    f = Filter()
    out = await f.inlet(_body())
    assert out["model"] == "m3llm-vision"

    f.valves.enabled = False
    out2 = await f.inlet(_body(model="m3llm"))
    assert out2["model"] == "m3llm"

    f.valves.enabled = True
    out3 = await f.inlet(_body(model="m3llm", messages=[_text_msg()]))
    assert out3["model"] == "m3llm"


def test_shell_preserves_public_api_and_aliases():
    import vision_router.vision_router as shell

    assert shell._has_image_content is has_image_content
    assert shell.has_image_content is has_image_content
    assert shell.maybe_rewrite_model is maybe_rewrite_model
    assert hasattr(shell, "Filter")
    # Valves defaults preserved
    f = shell.Filter()
    assert f.valves.enabled is True
    assert f.valves.vision_model == "m3llm-vision"
    assert f.toggle is True
