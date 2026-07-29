# -*- coding: utf-8 -*-
"""Tests unitaires pour vision_router."""
import pytest
from vision_router import Filter, _has_image_content


def _msg(role, content):
    return {"role": role, "content": content}


def _image_msg(role="user", text="décris cette image"):
    return {
        "role": role,
        "content": [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,abc"}},
        ],
    }


class TestHasImageContent:
    def test_empty_messages(self):
        assert _has_image_content([]) is False

    def test_string_content_no_image(self):
        assert _has_image_content([_msg("user", "hello")]) is False

    def test_list_content_no_image(self):
        assert _has_image_content(
            [{"role": "user", "content": [{"type": "text", "text": "hi"}]}]
        ) is False

    def test_image_in_user_message(self):
        assert _has_image_content([_image_msg()]) is True

    def test_image_in_assistant_message(self):
        assert _has_image_content([_image_msg(role="assistant")]) is True

    def test_image_in_one_of_many_messages(self):
        msgs = [_msg("user", "hi"), _msg("assistant", "hello"), _image_msg()]
        assert _has_image_content(msgs) is True

    def test_none_content(self):
        assert _has_image_content([{"role": "user", "content": None}]) is False


class TestInletRewrite:
    @pytest.mark.asyncio
    async def test_no_images_no_rewrite(self):
        f = Filter()
        body = {"model": "m3llm", "messages": [_msg("user", "hello")]}
        result = await f.inlet(body)
        assert result["model"] == "m3llm"

    @pytest.mark.asyncio
    async def test_image_rewrites_to_vision(self):
        f = Filter()
        body = {"model": "m3llm", "messages": [_image_msg()]}
        result = await f.inlet(body)
        assert result["model"] == "m3llm-vision"

    @pytest.mark.asyncio
    async def test_already_vision_model_no_rewrite(self):
        f = Filter()
        body = {"model": "m3llm-vision", "messages": [_image_msg()]}
        result = await f.inlet(body)
        assert result["model"] == "m3llm-vision"

    @pytest.mark.asyncio
    async def test_disabled_valve_no_rewrite(self):
        f = Filter()
        f.valves.enabled = False
        body = {"model": "m3llm", "messages": [_image_msg()]}
        result = await f.inlet(body)
        assert result["model"] == "m3llm"

    @pytest.mark.asyncio
    async def test_empty_messages_no_rewrite(self):
        f = Filter()
        body = {"model": "m3llm", "messages": []}
        result = await f.inlet(body)
        assert result["model"] == "m3llm"

    @pytest.mark.asyncio
    async def test_string_content_no_rewrite(self):
        f = Filter()
        body = {"model": "m3llm", "messages": [_msg("user", "hello world")]}
        result = await f.inlet(body)
        assert result["model"] == "m3llm"

    @pytest.mark.asyncio
    async def test_custom_vision_model_valve(self):
        f = Filter()
        f.valves.vision_model = "custom-vision"
        body = {"model": "m3llm", "messages": [_image_msg()]}
        result = await f.inlet(body)
        assert result["model"] == "custom-vision"

    @pytest.mark.asyncio
    async def test_image_in_history_rewrites(self):
        f = Filter()
        body = {
            "model": "m3llm",
            "messages": [
                _image_msg(role="user", text="voici une image"),
                _msg("assistant", "je vois..."),
                _msg("user", "décris-la à nouveau"),
            ],
        }
        result = await f.inlet(body)
        assert result["model"] == "m3llm-vision"

    @pytest.mark.asyncio
    async def test_reasoning_model_with_image_rewrites(self):
        f = Filter()
        body = {"model": "m3llm-reasoning", "messages": [_image_msg()]}
        result = await f.inlet(body)
        assert result["model"] == "m3llm-vision"
