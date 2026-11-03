# -*- coding: utf-8 -*-
"""Kernel tests for msa_tunisien_filter (issue #244 P1.2 / AC-3).

Table-driven, no network. Pins: lexicon integrity (entry count captured
BEFORE the move: 2083), known translation pairs incl. prefix-stripping,
sacred-region ﴿﴾ preservation, U+2060 watermark stripping, StreamBuffer
batching/isolation, pure dict walkers, shell re-exports, and the gardener
compat import path.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
for _p in (_HERE, _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest

import msa_tunisien_filter_kernel as k

OPEN = "\uFD3B"   # ﴿
CLOSE = "\uFD3A"  # ﴾
WM = "\u2060"     # word joiner

# Captured from the ORIGINAL pre-move msa_tunisien_filter.MSA_TO_TUNISIAN
# (len() of the live dict) before the kernel extraction.
EXPECTED_MAP_ENTRIES = 2083


def test_map_entry_count_matches_pre_move_original():
    assert len(k.MSA_TO_TUNISIAN) == EXPECTED_MAP_ENTRIES


# --- known translation pairs (5 direct + prefixed cases) ----------------------

KNOWN_PAIRS = [
    ("أين", "وين"),
    ("الشغل", "الخدمة"),
    ("مستشفى", "صبيطار"),
    ("أخي", "خويا"),
    ("أوكي", "باهي"),
]


@pytest.mark.parametrize("src,dst", KNOWN_PAIRS)
def test_known_map_pairs(src, dst):
    assert k.MSA_TO_TUNISIAN[src] == dst
    assert k.replace_exact_words(src) == dst


PREFIX_CASES = [
    # single Arabic prefix stripping (و/ب + stem)
    ("وتقدر", "وتنجم"),
    ("بتقدر", "بتنجم"),
    # punctuation preserved
    ("أين؟", "وين؟"),
    # وَلل compound-prefix stripping — behavior pinned verbatim from the
    # pre-move module (_lookup_with_prefix("وللمستشفى") == "لصبيطار").
    ("وللمستشفى", "لصبيطار"),
    ("للمستشفى", "لصبيطار"),
    # phrase + sentence level
    ("هذا سريع جداً", "موش سريع برشا"),
]


@pytest.mark.parametrize("src,dst", PREFIX_CASES)
def test_prefix_and_phrase_cases(src, dst):
    assert k.replace_exact_words(src) == dst


def test_lookup_with_prefix_direct_and_prefixed():
    assert k.lookup_with_prefix("أين") == "وين"
    assert k.lookup_with_prefix("والشغل") == "والخدمة"
    assert k.lookup_with_prefix("بالشغل") == "بالخدمة"
    assert k.lookup_with_prefix("كلمةغيرموجودة") is None


def test_no_match_passthrough():
    assert k.replace_exact_words("كلمةغيرموجودة") == "كلمةغيرموجودة"


def test_replace_exact_words_raw_variant():
    assert k.replace_exact_words_raw("أين؟") == "وين؟"


def test_is_punct_or_space():
    assert k.is_punct_or_space("") is True
    assert k.is_punct_or_space(" ") is True
    assert k.is_punct_or_space("؟") is True
    assert k.is_punct_or_space("أين") is False


# --- sacred-region protection (S3) and watermark (S2) --------------------------

def test_s3_ornate_region_preserved_markers_kept():
    out = k.replace_exact_words(OPEN + "أين" + CLOSE + " الشغل")
    assert out == OPEN + "أين" + CLOSE + " الخدمة"


def test_s2_watermark_region_stripped_content_kept():
    out = k.replace_exact_words(WM + "أين" + WM + " الشغل")
    assert out == "أين الخدمة"
    assert WM not in out


def test_s3_unclosed_protects_to_end():
    out = k.replace_exact_words(OPEN + "أين الشغل")
    assert out == OPEN + "أين الشغل"


HAS_UNCLOSED_CASES = [
    ("", False),
    ("أين الشغل", False),
    (OPEN + "أين", True),
    (OPEN + "أين" + CLOSE, False),
    (WM + "أين", True),
    (WM + "أين" + WM, False),
]


@pytest.mark.parametrize("text,expected", HAS_UNCLOSED_CASES)
def test_has_unclosed_protection_table(text, expected):
    assert k.has_unclosed_protection(text) is expected


HAS_ARABIC_CASES = [
    ("", False),
    ("abc", False),
    ("123 456", False),
    ("أين", True),
    ("abc أين", True),
    ("français seulement", False),
]


@pytest.mark.parametrize("text,expected", HAS_ARABIC_CASES)
def test_has_arabic_table(text, expected):
    assert k.has_arabic(text) is expected


# --- StreamBuffer ----------------------------------------------------------------

def test_stream_buffer_batch_threshold_is_50():
    assert k._STREAM_BATCH_CHARS == 50
    sb = k.StreamBuffer()
    filler = "ا" * 49  # unmatched Arabic char — passes through unchanged
    assert sb.feed(filler) == ""
    assert len(sb) == 49
    # crossing the 50-char threshold flushes the transformed batch
    out = sb.feed("ا")
    assert out == filler + "ا"
    assert len(sb) == 0


def test_stream_buffer_defers_below_threshold():
    sb = k.StreamBuffer()
    assert sb.feed("أين") == ""
    assert sb == "أين"          # str-interop equality (existing tests rely on it)
    assert bool(sb) is True
    assert sb.flush() == "وين"  # flush transforms the tail
    assert len(sb) == 0
    assert bool(sb) is False
    assert sb.flush() == ""


def test_stream_buffer_non_arabic_passthrough():
    sb = k.StreamBuffer()
    assert sb.feed("bonjour") == "bonjour"
    assert len(sb) == 0


def test_stream_buffer_unclosed_protection_holds_flush():
    sb = k.StreamBuffer()
    chunk = OPEN + "أين " * 20  # >50 chars but protection is unclosed
    assert sb.feed(chunk) == ""
    assert len(sb) == len(chunk)
    # closing the region allows the batch out, markers preserved
    out = sb.feed(CLOSE)
    assert out.startswith(OPEN)
    assert out.endswith(CLOSE)
    assert len(sb) == 0


def test_stream_buffer_take_raw():
    sb = k.StreamBuffer()
    sb.feed("أين")
    assert sb.take_raw() == "أين"
    assert len(sb) == 0


def test_stream_buffer_str_interop():
    sb = k.StreamBuffer()
    sb.feed("أين")
    assert sb == "أين"
    assert "أي" in sb
    assert ("x" + sb) == "xأين"
    assert str(sb) == "أين"
    assert k.StreamBuffer() == ""


def test_stream_buffers_isolated():
    """Review Focus #5: two StreamBuffer instances fed interleaved must not
    cross-contaminate — each buffer's emission sequence + raw remainder must
    be byte-identical to feeding the SAME chunks to a solo buffer. Both
    inputs cross the 50-char batch threshold, so a mid-stream flush occurs
    and a shared buffer would visibly mix the two streams."""
    a_chunks = ["الشطرنج", " ", "لعبة", " ", "مليحة", " ", "و", " ",
                "نقدر", " ", "نلعبوها", " ", "كل", " ", "يوم", " ",
                "مليحة", " ", "برشا"]
    b_chunks = ["الأخبار", " ", "اليوم", " ", "مليحة", " ", "و", " ",
                "نقدر", " ", "نقراها", " ", "كل", " ", "صباح", " ",
                "مليحة", " ", "برشا"]
    sb_a, sb_b = k.StreamBuffer(), k.StreamBuffer()
    out_a, out_b = [], []
    for i in range(max(len(a_chunks), len(b_chunks))):
        if i < len(a_chunks):
            out_a.append(sb_a.feed(a_chunks[i]))
        if i < len(b_chunks):
            out_b.append(sb_b.feed(b_chunks[i]))
    full_a = "".join(out_a) + sb_a.take_raw()
    full_b = "".join(out_b) + sb_b.take_raw()

    # interleaved feeding must equal solo feeding, byte for byte
    solo_a, solo_b = k.StreamBuffer(), k.StreamBuffer()
    expect_a = "".join(solo_a.feed(c) for c in a_chunks) + solo_a.take_raw()
    expect_b = "".join(solo_b.feed(c) for c in b_chunks) + solo_b.take_raw()
    assert full_a == expect_a
    assert full_b == expect_b
    # the batch threshold was actually crossed (mid-stream flush happened)
    assert any(out_a) and any(out_b)
    # no cross-contamination between the two streams
    assert full_a != full_b
    assert "الأخبار" not in full_a
    assert "الشطرنج" not in full_b


# --- pure dict walkers -----------------------------------------------------------

def test_extract_and_set_content_str_form():
    msg = {"role": "assistant", "content": "أين"}
    assert k.extract_content(msg) == "أين"
    k.set_content(msg, "وين")
    assert msg["content"] == "وين"


def test_extract_and_set_content_list_form():
    msg = {"role": "assistant", "content": [
        {"type": "image_url", "image_url": {}},
        {"type": "text", "text": "أين"},
    ]}
    assert k.extract_content(msg) == "أين"
    k.set_content(msg, "وين")
    assert msg["content"][1]["text"] == "وين"


def test_set_content_list_without_text_part_appends():
    msg = {"content": [{"type": "image_url"}]}
    k.set_content(msg, "وين")
    assert msg["content"][-1] == {"type": "text", "text": "وين"}


def _responses_message(text="أين الشغل"):
    return {
        "role": "assistant",
        "content": "",
        "output": [
            {"type": "reasoning", "content": [{"type": "text", "text": "internal"}]},
            {"type": "message", "content": [{"type": "output_text", "text": text}]},
        ],
    }


def test_extract_output_text():
    assert k.extract_output_text(_responses_message("أين")) == "أين"
    assert k.extract_output_text({"role": "assistant", "content": ""}) == ""


def test_append_to_last_output_text():
    msg = _responses_message("أين")
    k.append_to_last_output_text(msg, " وين")
    assert k.extract_output_text(msg) == "أين وين"
    # creates the structure when missing
    empty = {"role": "assistant"}
    k.append_to_last_output_text(empty, "صباح")
    assert k.extract_output_text(empty) == "صباح"


def test_transform_output_text():
    msg = _responses_message("أين")
    k.transform_output_text(msg)
    assert k.extract_output_text(msg) == "وين"


def test_transform_choices():
    body = {"choices": [
        {"message": {"role": "assistant", "content": "أين"}},
        {"delta": {"content": "الشغل"}},
    ]}
    out = k.transform_choices(body)
    assert out["choices"][0]["message"]["content"] == "وين"
    assert out["choices"][1]["delta"]["content"] == "الخدمة"
    assert k.transform_choices({}) == {}


def test_transform_all_assistant_messages():
    body = {"messages": [
        {"role": "user", "content": "أين"},
        {"role": "assistant", "content": "الشغل"},
        _responses_message("أين"),
    ]}
    out = k.transform_all_assistant_messages(body)
    assert out["messages"][0]["content"] == "أين"          # user untouched
    assert out["messages"][1]["content"] == "الخدمة"
    assert k.extract_output_text(out["messages"][2]) == "وين"
    assert k.transform_all_assistant_messages({}) == {}


# --- shell compat ------------------------------------------------------------------

def test_shell_reexports_and_underscore_aliases():
    import msa_tunisien_filter as shell

    assert shell.MSA_TO_TUNISIAN is k.MSA_TO_TUNISIAN
    assert shell.replace_exact_words is k.replace_exact_words
    assert shell._replace_exact_words_raw is k.replace_exact_words_raw
    assert shell._lookup_with_prefix is k.lookup_with_prefix
    assert shell._has_arabic is k.has_arabic
    assert shell._has_unclosed_protection is k.has_unclosed_protection
    assert shell._is_punct_or_space is k.is_punct_or_space
    assert shell._STREAM_BATCH_CHARS == k._STREAM_BATCH_CHARS
    assert shell.StreamBuffer is k.StreamBuffer
    f = shell.Filter()
    assert f.valves.enabled is True
    assert f.valves.transform_inlet is False
    assert f._stream_bufs == {}
    assert f._buf_key({"chat_id": "c1"}) == "c1"
    assert f._buf_key(None) == "__default__"
    assert f._buf_key({}) == "__default__"


@pytest.mark.asyncio
async def test_shell_stream_buffers_per_key_and_outlet_flushes_tail():
    import msa_tunisien_filter as shell

    f = shell.Filter()
    ev = await f.stream({"content": "أين"}, __metadata__={"chat_id": "k1"})
    assert ev["content"] == ""                     # deferred below threshold
    assert f._stream_bufs.get("k1") == "أين"       # raw string interop
    assert "k2" not in f._stream_bufs

    body = {"messages": [{"role": "assistant", "content": ""}]}
    out = await f.outlet(body, __metadata__={"chat_id": "k1"})
    assert out["messages"][0]["content"] == "وين"  # tail flushed + transformed
    assert "k1" not in f._stream_bufs


def test_msa_compat():
    """Gardener depends on this EXACT import path
    (plugins/tools/gardener/gardener.py:44)."""
    from plugins.functions.msa_tunisien_filter.msa_tunisien_filter import replace_exact_words

    assert callable(replace_exact_words)
    assert replace_exact_words("أين") == "وين"
    # the namespace-package shell re-exports the very same kernel function
    assert replace_exact_words is k.replace_exact_words
