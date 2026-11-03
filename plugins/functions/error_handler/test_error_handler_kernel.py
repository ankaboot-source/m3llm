# -*- coding: utf-8 -*-
"""Kernel tests for error_handler (issue #244 P1.2 / AC-3).

Table-driven classification fixtures per pattern family, message
formatting, body/choices transforms, reasoning-field stripping, and
shell delegation (BOTH Inlet and Filter classes). No network.
"""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest

import error_handler_kernel as k


# --- classification tables -------------------------------------------------

RATE_LIMIT_TEXTS = [
    "Rate limit exceeded for end_user: 55110a23-f0d7-4a3f. Limit type: tokens.",
    "rate_limit_exceeded",
    "rate_limited",
    "Rate limit",
    "You hit your tokens per minute limit.",
    "Your quota exceeded the monthly budget.",
    "ExceededBudget: budget exhausted",
]

PROVIDER_UNAVAILABLE_TEXTS = [
    "MidStreamFallbackError: no deployment available",
    "provider_unavailable",
    "Network connection lost while streaming",
    "APIError: upstream failed",
    "OpenrouterException: provider down",
    "ConnectionError: cannot reach upstream",
    "Connection timed out after 30s",
    "503 Service Unavailable",
    "Server Connection Error",
    "model context window too small",
    "max output tokens exceeded",
]

BAD_REQUEST_TEXTS = [
    "BadRequestError: invalid payload",
    "extra_forbidden: reasoning_details",
    "Extra inputs are not permitted",
    "400 Bad Request",
]

GENERIC_ERROR_TEXTS = [
    "Something went wrong on our side",
    "internal failure while processing",
    "unable to process the request",
    "request failed unexpectedly",
]

NON_ERROR_TEXTS = [
    "Bonjour, comment ça va ?",
    "The weather in Tunis is nice today.",
    "Voici votre résumé en trois points.",
]


@pytest.mark.parametrize("text", RATE_LIMIT_TEXTS)
def test_rate_limit_family(text):
    assert k.is_rate_limit_error(text) is True


@pytest.mark.parametrize("text", PROVIDER_UNAVAILABLE_TEXTS)
def test_provider_unavailable_family(text):
    assert k.is_provider_unavailable_error(text) is True


@pytest.mark.parametrize("text", BAD_REQUEST_TEXTS)
def test_bad_request_family(text):
    assert k.is_bad_request_error(text) is True


@pytest.mark.parametrize("text", GENERIC_ERROR_TEXTS)
def test_generic_error_response_family(text):
    assert k.is_error_response(text) is True


@pytest.mark.parametrize("text", NON_ERROR_TEXTS)
def test_non_errors_match_nothing(text):
    assert k.is_rate_limit_error(text) is False
    assert k.is_provider_unavailable_error(text) is False
    assert k.is_bad_request_error(text) is False
    assert k.is_error_response(text) is False


# --- message formatting ----------------------------------------------------

def _valves():
    return SimpleNamespace(
        rate_limit_message=k.RATE_LIMIT_MESSAGE,
        provider_unavailable_message=k.PROVIDER_UNAVAILABLE_MESSAGE,
        generic_error_message=k.GENERIC_ERROR_MESSAGE,
    )


def test_format_rate_limit_with_reset_time():
    text = (
        "Rate limit exceeded for end_user: abc. Limit type: tokens. "
        "Limit resets at: 2026-04-27 21:16:00 UTC"
    )
    msg = k.format_error_message(text, _valves())
    assert msg.startswith(k.RATE_LIMIT_MESSAGE)
    assert "⏰ Disponible à 2026-04-27 21:16:00 UTC" in msg


def test_format_rate_limit_without_reset_time():
    assert k.format_error_message("rate_limited", _valves()) == k.RATE_LIMIT_MESSAGE


def test_format_provider_unavailable():
    assert k.format_error_message("503 Service Unavailable", _valves()) == k.PROVIDER_UNAVAILABLE_MESSAGE


def test_format_generic_fallback():
    assert k.format_error_message("something went wrong", _valves()) == k.GENERIC_ERROR_MESSAGE


def test_bilingual_constants_present():
    for msg in (k.RATE_LIMIT_MESSAGE, k.PROVIDER_UNAVAILABLE_MESSAGE, k.GENERIC_ERROR_MESSAGE):
        assert "سَمْحْنِي" in msg  # Tunisian Arabic part
        assert msg.strip()
    assert "machine à café" in k.PROVIDER_UNAVAILABLE_MESSAGE


def test_kernel_tables_present():
    assert k.RATE_LIMIT_PATTERNS and k.PROVIDER_UNAVAILABLE_PATTERNS
    assert k.BAD_REQUEST_PATTERNS and k.ERROR_PATTERNS
    assert k.RESET_TIME_PATTERN
    assert k.REASONING_FIELDS_TO_STRIP == (
        "reasoning_details", "reasoning_content", "reasoning_items", "reasoning",
    )


# --- body / choices transforms ---------------------------------------------

def test_transform_error_body_dict_form():
    body = {"error": {"message": "Rate limit exceeded", "code": 429}}
    out = k.transform_error_body(body, _valves())
    assert out["error"]["message"] == k.RATE_LIMIT_MESSAGE
    assert out["error"]["code"] == 429
    # original not mutated (shallow copies)
    assert body["error"]["message"] == "Rate limit exceeded"


def test_transform_error_body_str_form():
    body = {"error": "503 Service Unavailable"}
    out = k.transform_error_body(body, _valves())
    assert out["error"] == k.PROVIDER_UNAVAILABLE_MESSAGE


def test_transform_error_body_non_error_passthrough():
    body = {"error": {"message": "Bonjour"}}
    assert k.transform_error_body(body, _valves()) == body
    body2 = {"content": "ok"}
    assert k.transform_error_body(body2, _valves()) == body2


def test_transform_choices_message_and_delta():
    body = {
        "choices": [
            {"message": {"role": "assistant", "content": "Rate limit exceeded"}},
            {"delta": {"content": "503 Service Unavailable"}},
        ]
    }
    out = k.transform_choices(body, _valves())
    assert out["choices"][0]["message"]["content"] == k.RATE_LIMIT_MESSAGE
    assert out["choices"][1]["delta"]["content"] == k.PROVIDER_UNAVAILABLE_MESSAGE


def test_transform_choices_empty():
    body = {"choices": []}
    assert k.transform_choices(body, _valves()) == body


EXTRACT_CONTENT_CASES = [
    ({"content": "plain"}, "plain"),
    ({"content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}, "a\nb"),
    ({"content": [{"type": "image_url", "image_url": {}}, "raw-str"]}, "raw-str"),
    ({}, ""),
]


@pytest.mark.parametrize("message,expected", EXTRACT_CONTENT_CASES)
def test_extract_content_table(message, expected):
    assert k.extract_content(message) == expected


def test_strip_reasoning_fields():
    body = {
        "messages": [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "hello", "reasoning_details": "x", "reasoning": "y"},
            "not-a-dict",
        ]
    }
    out = k.strip_reasoning_fields(body)
    assert out["messages"][1] == {"role": "assistant", "content": "hello"}
    assert out["messages"][0] == {"role": "user", "content": "hi"}
    assert out["messages"][2] == "not-a-dict"
    # original untouched
    assert "reasoning_details" in body["messages"][1]


def test_strip_reasoning_fields_noop():
    body = {"messages": [{"role": "user", "content": "hi"}]}
    assert k.strip_reasoning_fields(body) == body
    assert k.strip_reasoning_fields({}) == {}


# --- shell delegation (BOTH Inlet and Filter) -------------------------------

def test_shell_module_reexports_and_aliases():
    import error_handler.error_handler as shell

    for name in (
        "RATE_LIMIT_PATTERNS", "RESET_TIME_PATTERN", "PROVIDER_UNAVAILABLE_PATTERNS",
        "REASONING_FIELDS_TO_STRIP", "BAD_REQUEST_PATTERNS", "ERROR_PATTERNS",
        "RATE_LIMIT_MESSAGE", "GENERIC_ERROR_MESSAGE", "PROVIDER_UNAVAILABLE_MESSAGE",
    ):
        assert getattr(shell, name) is getattr(k, name), name
    assert shell._is_rate_limit_error is k.is_rate_limit_error
    assert shell._is_provider_unavailable_error is k.is_provider_unavailable_error
    assert shell._is_bad_request_error is k.is_bad_request_error
    assert shell._is_error_response is k.is_error_response
    assert shell.strip_reasoning_fields is k.strip_reasoning_fields


def test_shell_inlet_class_delegates():
    from error_handler import Inlet

    inlet = Inlet()
    assert inlet.ERROR_PATTERNS == k.ERROR_PATTERNS
    assert inlet._is_rate_limit_error("rate_limited") is True
    assert inlet._is_provider_unavailable_error("503") is True
    assert inlet._is_error_response("something went wrong") is True
    assert inlet._is_bad_request_error("extra_forbidden") is True
    assert inlet._format_error_message("rate_limited") == k.RATE_LIMIT_MESSAGE
    body = {"error": {"message": "rate_limited"}}
    assert inlet._transform_error_body(body)["error"]["message"] == k.RATE_LIMIT_MESSAGE
    stripped = inlet.inlet({"messages": [{"role": "assistant", "reasoning_content": "r"}]})
    assert stripped["messages"] == [{"role": "assistant"}]


def test_shell_filter_class_delegates():
    from error_handler import Filter

    f = Filter()
    assert f.ERROR_PATTERNS == k.ERROR_PATTERNS
    assert f._is_rate_limit_error("Rate limit") is True
    assert f._extract_content({"content": [{"type": "text", "text": "a"}]}) == "a"
    assert f._format_error_message("503") == k.PROVIDER_UNAVAILABLE_MESSAGE
    body = {"choices": [{"message": {"content": "rate_limited"}}]}
    out = f._transform_choices(body)
    assert out["choices"][0]["message"]["content"] == k.RATE_LIMIT_MESSAGE
    assert f._transform_error_body({"error": "rate_limited"})["error"] == k.RATE_LIMIT_MESSAGE


@pytest.mark.asyncio
async def test_shell_filter_stream_rewrites_error_event():
    from error_handler import Filter

    f = Filter()
    event = {"error": {"message": "Rate limit exceeded"}}
    out = await f.stream(event)
    assert out["error"]["message"] == k.RATE_LIMIT_MESSAGE


@pytest.mark.asyncio
async def test_shell_filter_outlet_transforms_error_body():
    from error_handler import Filter

    f = Filter()
    out = await f.outlet({"error": {"message": "503 Service Unavailable"}})
    assert out["error"]["message"] == k.PROVIDER_UNAVAILABLE_MESSAGE


def test_shell_inlet_outlet_sync_still_works():
    from error_handler import Inlet

    inlet = Inlet()
    out = inlet.outlet({"error": {"message": "rate_limited"}})
    assert out["error"]["message"] == k.RATE_LIMIT_MESSAGE
