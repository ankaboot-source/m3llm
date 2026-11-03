# -*- coding: utf-8 -*-
"""
title: MSA-to-Tunisian
description: Transforme l'arabe MSA (Standard) en dialecte tunisien
Version: 11.0.0 - Barcha lexicon integration (293 new verb/adj/color pairs) + MADAR noise cleanup (122 key==value no-ops removed)
"""


# ruff: noqa: UP009, UP045, RUF019
# ^ Inherited from verbatim-moved legacy code (frontmatter coding line,
#   OWUI Optional[...] dunder signatures, outlet key-check idiom). Task 3
#   moves the plugin code UNCHANGED by design (issue #244 P1.2 / AC-3).

import os as _os
import sys as _sys
from typing import Optional

from pydantic import BaseModel, Field

# The kernel lives beside this shell. OpenWebUI loads this file standalone
# (spec_from_file_location), pytest imports it top-level from the plugin
# dir, and the gardener imports it as a namespace-package module — make
# the kernel import work in every loading style.
_KERNEL_DIR = _os.path.dirname(_os.path.abspath(__file__))
if _KERNEL_DIR not in _sys.path:
    _sys.path.insert(0, _KERNEL_DIR)

from msa_tunisien_filter_kernel import (
    _ARABIC_PREFIXES,
    _ARABIC_RANGE,
    _BOUNDARY_RE,
    _CLOSE_ORNATE,
    _COMPOUND_PREFIXES,
    _MULTI_WORD_ENTRIES,
    _OPEN_ORNATE,
    _PUNCT,
    _PUNCT_PATTERN,
    _S2_REGION,
    _S3_REGION,
    _STREAM_BATCH_CHARS,
    _WATERMARK,
    MSA_TO_TUNISIAN,
    StreamBuffer,
    append_to_last_output_text,
    extract_content,
    extract_output_text,
    has_arabic,
    has_unclosed_protection,
    is_punct_or_space,
    lookup_with_prefix,
    replace_exact_words,
    replace_exact_words_raw,
    set_content,
    transform_all_assistant_messages,
    transform_choices,
    transform_output_text,
)

# Underscore aliases — moved names re-exported under their legacy private
# names so existing call sites and tests keep working.
_lookup_with_prefix = lookup_with_prefix
_replace_exact_words_raw = replace_exact_words_raw
_has_arabic = has_arabic
_has_unclosed_protection = has_unclosed_protection
_is_punct_or_space = is_punct_or_space

__all__ = [
    "MSA_TO_TUNISIAN",
    "_ARABIC_PREFIXES",
    "_ARABIC_RANGE",
    "_BOUNDARY_RE",
    "_CLOSE_ORNATE",
    "_COMPOUND_PREFIXES",
    "_MULTI_WORD_ENTRIES",
    "_OPEN_ORNATE",
    "_PUNCT",
    "_PUNCT_PATTERN",
    "_S2_REGION",
    "_S3_REGION",
    "_STREAM_BATCH_CHARS",
    "_WATERMARK",
    "Filter",
    "StreamBuffer",
    "append_to_last_output_text",
    "extract_content",
    "extract_output_text",
    "has_arabic",
    "has_unclosed_protection",
    "is_punct_or_space",
    "lookup_with_prefix",
    "replace_exact_words",
    "replace_exact_words_raw",
    "set_content",
    "transform_all_assistant_messages",
    "transform_choices",
    "transform_output_text",
]


class Filter:
    class Valves(BaseModel):
        enabled: bool = Field(default=True, description="Activer la transformation MSA vers Tunisien")
        transform_inlet: bool = Field(default=False, description="Transformer l'entrée utilisateur (inlet)")

    def __init__(self):
        self.valves = self.Valves()
        self.toggle = True
        # Per-chat streaming buffer. OpenWebUI caches Filter instances as
        # singletons (app.state.FUNCTIONS[function_id]), so a single string
        # buffer here would be shared across concurrent chats for the same
        # user, causing cross-chat stream contamination (one chat's tail
        # fragment prepended to another chat's output). Keying by chat_id
        # isolates each concurrent stream's accumulator. See AGENTS.md
        # "Cross-chat stream contamination" section for the full root-cause
        # analysis.
        self._stream_bufs: dict[str, StreamBuffer] = {}

    def _buf_key(self, __metadata__: Optional[dict]) -> str:
        """Resolve the per-stream buffer key from metadata. Falls back to
        a constant when chat_id is unavailable (e.g. legacy callers or
        tests that pass no metadata) so the filter still works in
        isolation."""
        if __metadata__ and __metadata__.get("chat_id"):
            return str(__metadata__["chat_id"])
        return "__default__"

    def _stream_buf(self, key: str) -> StreamBuffer:
        """Get-or-create the per-key StreamBuffer.

        The buffer object PERSISTS in _stream_bufs across stream() calls
        (the legacy code re-stored a raw string on every event; the
        StreamBuffer mutates in place). Plain-str values (legacy state)
        are defensively wrapped.
        """
        buf = self._stream_bufs.get(key)
        if isinstance(buf, StreamBuffer):
            return buf
        if buf is None:
            buf = StreamBuffer()
        else:
            buf = StreamBuffer(str(buf))
        self._stream_bufs[key] = buf
        return buf

    def _extract_content(self, message: dict) -> str:
        return extract_content(message)

    def _set_content(self, message: dict, text: str) -> None:
        set_content(message, text)

    def _extract_output_text(self, message: dict) -> str:
        return extract_output_text(message)

    def _append_to_last_output_text(self, message: dict, text: str) -> None:
        append_to_last_output_text(message, text)

    def _transform_output_text(self, message: dict) -> None:
        transform_output_text(message)

    def _transform_all_assistant_messages(self, body: dict) -> dict:
        return transform_all_assistant_messages(body)

    def _transform_choices(self, body: dict) -> dict:
        return transform_choices(body)

    async def inlet(self, body: dict, __user__: Optional[dict] = None,
                    __metadata__: Optional[dict] = None) -> dict:
        if not self.valves.enabled or not self.valves.transform_inlet:
            return body

        messages = body.get("messages", [])
        if not messages:
            return body

        for msg in messages:
            if msg.get("role") not in ("user",):
                continue
            content = self._extract_content(msg)
            if content:
                self._set_content(msg, replace_exact_words(content))

        return body

    async def stream(self, event: dict,
                     __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        if not self.valves.enabled:
            return event

        key = self._buf_key(__metadata__)
        buf = self._stream_buf(key)

        # --- Responses API path ----------------------------------------
        # OpenWebUI streams Responses-API models as typed SSE events:
        #   response.output_text.delta          — visible text chunk
        #   response.reasoning_text.delta       — reasoning chunk
        #   response.function_call_arguments.*  — tool-call args
        #   response.output_item.added/.done    — block lifecycle
        #   response.content_part.added/.done   — content part lifecycle
        #   response.completed                  — stream end
        # Text lives in event["delta"], NOT event["content"] or
        # event["choices"]. The Chat Completions path below reads those
        # legacy keys, so without this branch the buffer is permanently
        # empty → MSA translation is a complete no-op for every
        # Responses-API model (which is what m3llm uses), and outlet()
        # has no tail to flush → stream-end tails are permanently lost.
        # See the 66d44fbb truncation root-cause analysis.
        event_type = event.get("type", "")
        if event_type.startswith("response."):
            if event_type == "response.output_text.delta":
                delta = event.get("delta") or ""
                if delta:
                    # Non-Arabic passthrough, mixed-language edge case,
                    # 50-char batch threshold and protection hold all live
                    # in StreamBuffer.feed — legacy semantics, preserved.
                    event["delta"] = buf.feed(delta)
                return event

            # response.completed — stream end. The event carries the full
            # output array at event["response"]["output"]. Flush any
            # buffered Arabic tail directly into that array so it is
            # folded into the DB upsert by handle_responses_streaming_event
            # (middleware.py:5225-5248). This bypasses the outlet() path
            # entirely, which is necessary because OpenWebUI's
            # outlet_filter_handler builds outlet_data with a SHALLOW
            # REFERENCE to messages_map[id]["output"] (middleware.py:3345),
            # so the change detector (lines 3391-3394) always sees
            # output_changed=False and skips the DB upsert — silently
            # dropping any tail appended by outlet(). See the 63e471a4
            # truncation root-cause analysis.
            if event_type == "response.completed" and buf:
                flushed = buf.flush()
                response = event.get("response")
                if isinstance(response, dict) and flushed:
                    output = response.get("output")
                    if isinstance(output, list):
                        # Find the last message block and append the tail
                        # to its last output_text part. Reuse the same
                        # helper logic as outlet() for consistency.
                        append_to_last_output_text(response, flushed)
                return event

            # Block boundary, reasoning delta, function-call delta, or
            # other Responses-API event. Keep any sub-threshold Arabic
            # tail in the buffer for response.completed (above) to flush
            # into event["response"]["output"]. We cannot flush it via
            # the event because boundary events don't carry a `delta`
            # field that handle_responses_streaming_event would fold into
            # the output. The tail persists across block boundaries and
            # is prepended to the next response.output_text.delta batch
            # — a minor display leak (the tail of block N appears at the
            # start of block N+1) but NOT data loss.
            return event

        # --- Chat Completions path (legacy / non-Responses models) -----
        has_content = False

        # Chat Completions stream-end: finish_reason is set on the last
        # chunk. Flush any buffered Arabic tail to choices[0].delta.content
        # so OpenWebUI's handler (middleware.py:4298, reads from
        # `delta.get('content')`) folds it into the output array. This
        # handles the most common truncation case — the stream-end tail —
        # before any other processing, so the tail is never lost.
        choices = event.get("choices", [])
        if choices:
            fr = choices[0].get("finish_reason")
            if fr and buf:
                flushed = buf.flush()
                delta = choices[0].setdefault("delta", {})
                delta["content"] = flushed
                return event

        content = event.get("content") or ""
        if content:
            # Batch the delta tokens: append to the raw buffer, then flush
            # the entire buffer through replace_exact_words in a single
            # regex / dictionary pass whenever it crosses the char
            # threshold. Otherwise defer the emit to the next call so the
            # next batch can join.
            has_content = True
            # Non-Arabic passthrough, batch threshold and protection hold
            # live in StreamBuffer.feed (legacy semantics).
            event["content"] = buf.feed(content)
            return event

        choices = event.get("choices", [])
        for choice in choices:
            delta = choice.get("delta") or choice.get("message") or {}
            c = delta.get("content") or ""
            if c:
                has_content = True
                # Non-Arabic passthrough (same rationale as above).
                delta["content"] = buf.feed(c)

        # Block boundary: this event carried no text content (function
        # call, reasoning transition, tool output, etc.). Flush any
        # sub-threshold tail through replace_exact_words so it is emitted
        # to the client and persisted to the DB. The previous behavior
        # (dropping the tail) permanently lost the text because outlet()
        # reads from the DB, which was populated by the already-truncated
        # stream chunks — there is no "authoritative source" to recover
        # from. See the bb461371 truncation root-cause analysis.
        #
        # The flushed tail must be written to choices[0].delta.content —
        # the field OpenWebUI's Chat Completions handler actually reads
        # (middleware.py:4298: `value = delta.get('content')`). OpenWebUI
        # never reads the top-level event["content"] for Chat Completions
        # streams; writing there is a silent no-op in production. If the
        # boundary event has no choices structure, create one so the
        # write is not lost.
        if not has_content and buf:
            flushed = buf.flush()
            if not choices:
                event["choices"] = [{"delta": {"content": ""}}]
                choices = event["choices"]
            delta = choices[0].setdefault("delta", {})
            delta["content"] = flushed

        return event

    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        # Flush any sub-threshold tail left in the streaming buffer.
        # The previous behavior (discarding the buffer) permanently lost
        # the tail because the body is built from stored stream chunks,
        # which never included the un-flushed tail. See the bb461371
        # truncation root-cause analysis.
        key = self._buf_key(__metadata__)
        buf = self._stream_bufs.pop(key, None)
        if isinstance(buf, StreamBuffer):
            tail = buf.take_raw()
        elif buf is None:
            tail = ""
        else:
            tail = str(buf)  # defensive: legacy plain-str value
        if not self.valves.enabled:
            return body

        if "choices" in body and body["choices"]:
            if tail:
                # Append the transformed tail to the last choice's
                # message content so it is persisted + displayed.
                last = body["choices"][-1]
                msg = last.get("message") or last.get("delta") or {}
                existing = self._extract_content(msg) or ""
                self._set_content(msg, existing + replace_exact_words(tail))
            return self._transform_choices(body)

        messages = body.get("messages", [])
        if messages:
            if tail:
                # Append the transformed tail to the last assistant
                # message so it is persisted + displayed. Try the
                # Responses-API output[] path first (where the real
                # user-visible text lives); fall back to the flat
                # content field for Chat Completions messages.
                for msg in reversed(messages):
                    if msg.get("role") == "assistant":
                        if isinstance(msg.get("output"), list):
                            self._append_to_last_output_text(
                                msg, replace_exact_words(tail))
                        else:
                            existing = self._extract_content(msg) or ""
                            self._set_content(
                                msg, existing + replace_exact_words(tail))
                        break
            return self._transform_all_assistant_messages(body)

        text = body.get("content", "")
        if text or tail:
            body["content"] = replace_exact_words(text + tail)
        return body
