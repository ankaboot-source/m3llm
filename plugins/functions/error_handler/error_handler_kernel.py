"""Pure kernel for the Error Handler filter (issue #244 P1.2 / AC-3).

Regex classification tables, bilingual user-facing messages and the pure
transform helpers, moved VERBATIM out of error_handler.py. Zero OWUI
imports, zero OWUI dunder params — the OWUI adapter surface (Inlet/Filter
classes, ``__event_emitter__`` plumbing) stays in error_handler.py.
"""

# ruff: noqa: F841, SIM114
# ^ Inherited from VERBATIM-moved legacy code: the unused ``text_lower``
#   locals and the same-arm predicate branches are historical quirks of
#   the pre-extraction plugin, preserved on purpose (issue #244 Task 3).

import re

RATE_LIMIT_PATTERNS = [
    r"Rate limit exceeded for end_user:",
    r"rate_limit_exceeded",
    r"rate_limited",
    r"Rate limit",
    r"tokens.*limit",
    r"quota.*exceeded",
    r"ExceededBudget:"
]

RESET_TIME_PATTERN = r"Limit resets at:\s*([\d\- :]+UTC)"

PROVIDER_UNAVAILABLE_PATTERNS = [
    r"MidStreamFallbackError",
    r"provider_unavailable",
    r"Network connection lost",
    r"APIError",
    r"OpenrouterException",
    r"ConnectionError",
    r"Connection timed out",
    r"Service Unavailable",
    r"Server Connection Error",
    r"503",
    r"context.window",
    r"max.*tokens.*exceeded",
]

# Champs ajoutés par les modèles de raisonnement (deepseek-v4-flash, hy3-preview,
# nemotron...) que les fournisseurs classiques (Mistral, OpenAI) rejettent avec une
# 400 "extra_forbidden". On les retire des messages assistant avant l'envoi.
REASONING_FIELDS_TO_STRIP = (
    "reasoning_details",
    "reasoning_content",
    "reasoning_items",
    "reasoning",
)

BAD_REQUEST_PATTERNS = [
    r"BadRequestError",
    r"extra_forbidden",
    r"Extra inputs are not permitted",
    r"400\s*Bad\s*Request",
]


RATE_LIMIT_MESSAGE = "Désolé, ma journée de travail avec vous est terminée pour aujourd'hui. Revenez demain ou souscrivez à l'offre Privilège.\n\nسَمْحْنِي كَمِلْتِ الْخِدْمَة مَعَاكِ لْيَوْم، ارْجَعْ غَدًا واخْتَر فِي عَرْض الْبَرِيلِيج."

GENERIC_ERROR_MESSAGE = "Désolé, je ne vais pas pouvoir continuer cette conversation.\n\nسَمْحْنِي، مَا نِجْمِش نْكَمْل مَعَاك فِي هَادِي الْمُحَادَثَة."

PROVIDER_UNAVAILABLE_MESSAGE = "Désolé, la machine à café est en panne. Laissez-moi essayer une autre machine...\n\nسَمْحْنِي، الْمَاكِينَة مَاخْدَمْتِش خَلِّينِي نْجَرِّب مَاكِينَة أُخْرَى..."


ERROR_PATTERNS = [
    r"error",
    r"exception",
    r"failed",
    r"failure",
    r"cannot",
    r"unable to",
    r"timeout",
    r"connection.*refused",
    r"not found",
    r"unauthorized",
    r"forbidden",
    r"went wrong",
    r"something went",
]


def is_bad_request_error(text: str) -> bool:
    """Détecte les erreurs 400 / extra_forbidden remontées par les fournisseurs."""
    for pattern in BAD_REQUEST_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def is_rate_limit_error(text: str) -> bool:
    text_lower = text.lower()
    for pattern in RATE_LIMIT_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def is_provider_unavailable_error(text: str) -> bool:
    for pattern in PROVIDER_UNAVAILABLE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def is_error_response(text: str) -> bool:
    """Check if response looks like an error"""
    text_lower = text.lower()
    for pattern in ERROR_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def format_error_message(error_text: str, valves) -> str:
    if is_rate_limit_error(error_text):
        msg = valves.rate_limit_message
        reset_match = re.search(RESET_TIME_PATTERN, error_text, re.IGNORECASE)
        if reset_match:
            reset_time = reset_match.group(1).strip()
            msg = f"{msg}\n\n⏰ Disponible à {reset_time} / Available at {reset_time}"
        return msg
    if is_provider_unavailable_error(error_text):
        return valves.provider_unavailable_message
    return valves.generic_error_message


def extract_content(message: dict) -> str:
    content = message.get("content", "")
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                parts.append(part.get("text", ""))
            elif isinstance(part, str):
                parts.append(part)
        return "\n".join(parts)
    return content


def transform_error_body(body: dict, valves) -> dict:
    """Transforme les erreurs au format {'error': {'message': '...'}}"""
    error = body.get("error")
    if isinstance(error, dict):
        msg = error.get("message", "")
        if msg and (is_rate_limit_error(msg) or is_provider_unavailable_error(msg) or is_error_response(msg)):
            formatted = format_error_message(msg, valves)
            body = dict(body)
            body["error"] = dict(error)
            body["error"]["message"] = formatted
    elif isinstance(error, str):
        if is_rate_limit_error(error) or is_provider_unavailable_error(error) or is_error_response(error):
            formatted = format_error_message(error, valves)
            body = dict(body)
            body["error"] = formatted
    return body


def transform_choices(body: dict, valves) -> dict:
    choices = body.get("choices", [])
    if not choices:
        return body

    for choice in choices:
        msg = choice.get("message") or choice.get("delta") or {}
        content = extract_content(msg)
        if content:
            formatted = format_error_message(content, valves)
            if is_rate_limit_error(content):
                msg["content"] = formatted
            elif is_provider_unavailable_error(content):
                msg["content"] = formatted
            elif is_error_response(content):
                msg["content"] = formatted
    return body


def strip_reasoning_fields(body: dict) -> dict:
    """Retire les champs de raisonnement des messages assistant avant envoi.

    Les modèles de raisonnement (deepseek-v4-flash, hy3-preview, nemotron) ajoutent
    `reasoning_details` / `reasoning_content` aux messages assistant. Mistral et
    d'autres fournisseurs stricts rejettent ces champs avec une 400 extra_forbidden.
    On les nettoie côté inlet pour éviter l'erreur.
    """
    messages = body.get("messages")
    if not isinstance(messages, list):
        return body
    new_messages = []
    changed = False
    for msg in messages:
        if not isinstance(msg, dict):
            new_messages.append(msg)
            continue
        if any(field in msg for field in REASONING_FIELDS_TO_STRIP):
            changed = True
            msg = {k: v for k, v in msg.items() if k not in REASONING_FIELDS_TO_STRIP}
        new_messages.append(msg)
    if changed:
        body = dict(body)
        body["messages"] = new_messages
    return body
