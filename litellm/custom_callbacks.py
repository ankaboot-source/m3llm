"""
LiteLLM Custom Callback + ASGI Middleware
Rewrites technical rate-limit and provider-unavailable error messages
with bilingual (French/Tunisian Arabic) user-friendly ones.

Loaded via  general_settings.custom_callback_path  in config-litellm.yaml.
"""

import json
import logging
import re

logger = logging.getLogger("m3llm.custom_callbacks")

RATE_LIMIT_MESSAGE = (
    "Désolé, ma journée de travail avec vous est terminée pour aujourd'hui. "
    "Revenez demain ou souscrivez à l'offre Privilège.\n\n"
    "سَمْحْنِي كَمِلْتِ الْخِدْمَة مَعَاكِ لْيَوْم، ارْجَعْ غَدًا واخْتَر فِي عَرْض الْبَرِيلِيج."
)

PROVIDER_UNAVAILABLE_MESSAGE = (
    "Désolé, la machine à café est en panne. Laissez-moi essayer une autre machine...\n\n"
    "سَمْحْنِي، الْمَاكِينَة مَاخْدَمْتِش خَلِّينِي نْجَرِّب مَاكِينَة أُخْرَى..."
)

RATE_LIMIT_PATTERNS = [
    r"rate.?limit.?exceeded",
    r"rate_limit",
    r"tokens.*limit",
    r"quota.*exceeded",
    r"exceededbudget",
]

PROVIDER_UNAVAILABLE_PATTERNS = [
    r"midstreamfallback",
    r"provider.?unavailable",
    r"network.?connection.?lost",
    r"server.?connection.?error",
    r"service.?unavailable",
    r"connection.?timed.?out",
    r"connection.?refused",
    r"overloaded",
]


def _is_rate_limit_error(text: str) -> bool:
    t = text.lower()
    return any(re.search(p, t) for p in RATE_LIMIT_PATTERNS)


def _is_provider_unavailable_error(text: str) -> bool:
    t = text.lower()
    return any(re.search(p, t) for p in PROVIDER_UNAVAILABLE_PATTERNS)


def _rewrite_error_body(body: bytes) -> bytes:
    try:
        data = json.loads(body)
    except (json.JSONDecodeError, TypeError):
        return body

    error = data.get("error")
    if not isinstance(error, dict):
        return body

    msg = error.get("message", "")
    if not msg:
        return body

    if _is_rate_limit_error(msg):
        data = dict(data)
        data["error"] = dict(error)
        data["error"]["message"] = RATE_LIMIT_MESSAGE
        data["error"]["type"] = "rate_limit_error"
        return json.dumps(data).encode()

    if _is_provider_unavailable_error(msg):
        data = dict(data)
        data["error"] = dict(error)
        data["error"]["message"] = PROVIDER_UNAVAILABLE_MESSAGE
        return json.dumps(data).encode()

    return body


class RateLimitMiddleware:
    """
    Pure-ASGI middleware that rewrites 429/502/503 error bodies.

    Non-error responses (including streaming SSE) pass through untouched
    with zero buffering overhead.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        buffering = False
        start_msg = None
        parts: list[bytes] = []

        async def _send(message):
            nonlocal buffering, start_msg

            if message["type"] == "http.response.start":
                code = message.get("status", 200)
                if code in (429, 502, 503):
                    buffering = True
                    start_msg = message
                    return
                await send(message)
                return

            if not buffering:
                await send(message)
                return

            parts.append(message.get("body", b""))
            if message.get("more_body", False):
                return

            body = b"".join(parts)
            body = _rewrite_error_body(body)

            headers = []
            for h_name, h_val in start_msg.get("headers", []):
                if h_name.lower() != b"content-length":
                    headers.append((h_name, h_val))
            headers.append((b"content-length", str(len(body)).encode()))

            await send({
                "type": "http.response.start",
                "status": start_msg.get("status", 200),
                "headers": headers,
            })
            await send({"type": "http.response.body", "body": body})

            buffering = False
            start_msg = None
            parts.clear()

        await self.app(scope, receive, _send)


class M3LLMCallback:
    """LiteLLM custom callback — logs rate-limit / provider events."""

    async def async_post_call_failure_hook(
        self, kwargs, user_api_key_dict, original_exception
    ):
        err = str(original_exception) if original_exception else ""
        if _is_rate_limit_error(err):
            logger.warning(
                "rate-limit hit for user=%s: %s",
                user_api_key_dict.get("user", "?"),
                err[:200],
            )
        elif _is_provider_unavailable_error(err):
            logger.warning(
                "provider unavailable for user=%s: %s",
                user_api_key_dict.get("user", "?"),
                err[:200],
            )


try:
    from litellm.proxy.proxy_server import app as _proxy_app

    _proxy_app.add_middleware(RateLimitMiddleware)
    logger.info("RateLimitMiddleware registered on LiteLLM proxy")
except Exception:
    logger.warning("RateLimitMiddleware could not be registered — will use default error messages")