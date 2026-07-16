"""
LiteLLM Custom Callback + ASGI Middleware
Rewrites technical rate-limit and provider-unavailable error messages
with bilingual (French/Tunisian Arabic) user-friendly ones.
Also monkey-patches reset_budget_job to handle null budget_limits in Prisma queries.

Loaded via  litellm_settings.callbacks  in config-litellm.yaml.
The m3llm_handler instance below is the entry point LiteLLM loads; all
module-level code (middleware registration, monkey-patches) runs as a
side effect of the import.
"""

import json
import logging
import re
from datetime import datetime
from typing import Any, Optional

logger = logging.getLogger("m3llm.custom_callbacks")

SUSPICIOUS_FINISH_REASONS = {None, "length"}
SUSPICIOUS_MAX_TOKENS = 20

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

BAD_REQUEST_PATTERNS = [
    r"badrequesterror",
    r"extra_forbidden",
    r"extra inputs are not permitted",
]

GENERIC_ERROR_MESSAGE = (
    "Désolé, je ne vais pas pouvoir continuer cette conversation.\n\n"
    "سَمْحْنِي، مَا نِجْمِش نْكَمْل مَعَاك فِي هَادِي الْمُحَادَثَة."
)


def _compile(patterns):
    return [re.compile(p, re.IGNORECASE) for p in patterns]


_RATE_LIMIT_RE = _compile(RATE_LIMIT_PATTERNS)
_PROVIDER_UNAVAILABLE_RE = _compile(PROVIDER_UNAVAILABLE_PATTERNS)
_BAD_REQUEST_RE = _compile(BAD_REQUEST_PATTERNS)


def _match_any(text, compiled_patterns):
    return any(p.search(text) for p in compiled_patterns)


def _is_rate_limit_error(error_text: str) -> bool:
    return _match_any(error_text, _RATE_LIMIT_RE)


def _is_provider_unavailable_error(error_text: str) -> bool:
    return _match_any(error_text, _PROVIDER_UNAVAILABLE_RE)


def _is_bad_request_error(error_text: str) -> bool:
    return _match_any(error_text, _BAD_REQUEST_RE)


def _rewrite_error_body(body: bytes) -> bytes:
    """Rewrite JSON error bodies from LiteLLM with friendly bilingual text.

    Logs the original error (for ops/debug) then replaces the user-facing
    message with a friendly bilingual one. Handles rate-limit, provider
    unavailable, and 400/BadRequestError (e.g. Mistral extra_forbidden on
    reasoning_details).
    """
    try:
        data = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return body

    if not isinstance(data, dict):
        return body

    detail = data.get("detail") or data.get("error", {})
    if isinstance(detail, dict):
        message = detail.get("message") or detail.get("error", "")
    else:
        message = str(detail)

    # Journalise l'erreur originale pour debug/ops (jamais exposée à l'utilisateur)
    if message:
        logger.warning(
            "upstream error rewritten: status=%s message=%s",
            data.get("status") or data.get("error", {}).get("code") if isinstance(data.get("error"), dict) else "?",
            message[:300],
        )

    if _is_rate_limit_error(message):
        data["detail"] = {"message": RATE_LIMIT_MESSAGE}
    elif _is_provider_unavailable_error(message):
        data["detail"] = {"message": PROVIDER_UNAVAILABLE_MESSAGE}
    elif _is_bad_request_error(message):
        data["detail"] = {"message": GENERIC_ERROR_MESSAGE}
    else:
        return body

    return json.dumps(data, ensure_ascii=False).encode("utf-8")


class RateLimitMiddleware:
    """ASGI middleware that intercepts outgoing error responses and rewrites them."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start_msg = None
        parts = []
        buffering = False

        async def _send(message):
            nonlocal start_msg, parts, buffering

            if message["type"] == "http.response.start":
                status = message.get("status", 200)
                is_json = any(
                    h_name.lower() == b"content-type" and b"application/json" in h_val.lower()
                    for h_name, h_val in message.get("headers", [])
                )
                if status >= 400 or (status == 200 and is_json):
                    start_msg = message
                    parts = []
                    buffering = True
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
            for h_name, h_val in (start_msg or {}).get("headers", []):
                if h_name.lower() != b"content-length":
                    headers.append((h_name, h_val))
            headers.append((b"content-length", str(len(body)).encode()))

            await send({
                "type": "http.response.start",
                "status": start_msg.get("status", 200) if start_msg else 200,
                "headers": headers,
            })
            await send({"type": "http.response.body", "body": body})

            buffering = False
            start_msg = None
            parts.clear()

        await self.app(scope, receive, _send)


REASONING_FIELDS_TO_STRIP = (
    "reasoning_details",
    "reasoning_content",
    "reasoning_items",
    "reasoning",
)


def _strip_reasoning_from_request(body: bytes) -> bytes:
    """Strip reasoning_* fields from the `messages` array of a chat completion request body.

    Reasoning models (deepseek, hy3, nemotron) add `reasoning_details` to assistant
    messages. When the request falls back to Mistral, it rejects these unknown
    fields with a 400 `extra_forbidden`. Stripping them at the proxy request layer
    prevents the 400 for ALL downstream paths (streaming, non-streaming, background
    tasks) regardless of whether OpenWebUI filters run.
    """
    try:
        data = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return body

    if not isinstance(data, dict):
        return body

    messages = data.get("messages")
    if not isinstance(messages, list):
        return body

    changed = False
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        for field in REASONING_FIELDS_TO_STRIP:
            if field in msg:
                del msg[field]
                changed = True

    if not changed:
        return body

    logger.info("stripped reasoning fields from %d messages", len(messages))
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


class StripReasoningMiddleware:
    """ASGI middleware that strips reasoning_* fields from incoming chat request bodies.

    Runs on the REQUEST path (before LiteLLM routes to the provider), so it
    prevents the Mistral 400 `extra_forbidden` on `reasoning_details` regardless
    of streaming mode, fallback routing, or whether OpenWebUI filters ran.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        # Only intercept chat completion + embedding-style POST bodies
        if method != "POST" or "/chat/completions" not in path:
            await self.app(scope, receive, send)
            return

        # Check content-type is JSON
        headers = scope.get("headers", []) or []
        is_json = any(
            h_name.lower() == b"content-type" and b"application/json" in h_val.lower()
            for h_name, h_val in headers
        )
        if not is_json:
            await self.app(scope, receive, send)
            return

        # Buffer the request body
        body_parts = []
        more_body = True
        while more_body:
            message = await receive()
            if message["type"] == "http.request":
                body_parts.append(message.get("body", b""))
                more_body = message.get("more_body", False)
            else:
                # http.disconnect or other — pass through
                await self.app(scope, receive, send)
                return

        original_body = b"".join(body_parts)
        new_body = _strip_reasoning_from_request(original_body)

        # If unchanged, replay original body downstream
        if new_body is original_body or new_body == original_body:
            # Replay buffered body via a new receive callable
            replayed = False

            async def _replay_receive():
                nonlocal replayed
                if not replayed:
                    replayed = True
                    return {
                        "type": "http.request",
                        "body": original_body,
                        "more_body": False,
                    }
                return {"type": "http.request", "body": b"", "more_body": False}

            await self.app(scope, _replay_receive, send)
            return

        # Body changed — send modified body downstream with updated content-length
        async def _modified_receive():
            return {"type": "http.request", "body": new_body, "more_body": False}

        # We need to rewrite the content-length header in scope
        new_headers = []
        for h_name, h_val in headers:
            if h_name.lower() == b"content-length":
                new_headers.append((h_name, str(len(new_body)).encode()))
            else:
                new_headers.append((h_name, h_val))
        scope = {**scope, "headers": new_headers}

        await self.app(scope, _modified_receive, send)


class M3LLMCallback:
    """LiteLLM custom callback — logs response metadata for observability."""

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

    async def async_log_success_event(
        self, kwargs: dict, response_obj: Any, start_time: datetime, end_time: datetime
    ):
        """Log structured response metadata for Grafana/Loki."""
        try:
            payload = _build_response_payload(
                kwargs=kwargs,
                response_obj=response_obj,
                start_time=start_time,
                end_time=end_time,
                status="success",
            )
            logger.info(json.dumps(payload, ensure_ascii=False, default=str))
        except Exception as e:
            logger.warning("failed to log success event: %s", e)

    async def async_log_failure_event(
        self, kwargs: dict, original_exception: Exception, start_time: datetime, end_time: datetime
    ):
        """Log structured failure metadata for Grafana/Loki."""
        try:
            payload = _build_response_payload(
                kwargs=kwargs,
                response_obj=None,
                start_time=start_time,
                end_time=end_time,
                status="failure",
            )
            payload["error"] = str(original_exception)[:500] if original_exception else None
            logger.warning(json.dumps(payload, ensure_ascii=False, default=str))
        except Exception as e:
            logger.warning("failed to log failure event: %s", e)


def _resolve_actual_model(kwargs: dict, response_obj: Any) -> Optional[str]:
    """Return the model that actually served the request."""
    if response_obj is not None:
        actual = getattr(response_obj, "model", None)
        if actual:
            return actual
        hidden = getattr(response_obj, "_hidden_params", None) or {}
        if hidden.get("model_id"):
            return hidden["model_id"]
        if hidden.get("custom_llm_provider"):
            return f"{hidden['custom_llm_provider']}/{kwargs.get('model', '?')}"
    litellm_params = kwargs.get("litellm_params", {}) or {}
    return litellm_params.get("model") or kwargs.get("model")


def _resolve_provider(kwargs: dict, response_obj: Any) -> Optional[str]:
    """Return the LLM provider that served the request."""
    if response_obj is not None:
        hidden = getattr(response_obj, "_hidden_params", None) or {}
        if hidden.get("custom_llm_provider"):
            return hidden["custom_llm_provider"]
    litellm_params = kwargs.get("litellm_params", {}) or {}
    return litellm_params.get("custom_llm_provider")


def _resolve_finish_reason(response_obj: Any) -> Optional[str]:
    if response_obj is None:
        return None
    choices = getattr(response_obj, "choices", None)
    if choices and len(choices) > 0:
        finish_reason = getattr(choices[0], "finish_reason", None)
        if finish_reason is not None:
            return finish_reason
    return getattr(response_obj, "finish_reason", None)


def _resolve_usage(response_obj: Any) -> dict:
    if response_obj is None:
        return {}
    usage = getattr(response_obj, "usage", None)
    if usage is None:
        return {}
    return {
        "prompt_tokens": getattr(usage, "prompt_tokens", None),
        "completion_tokens": getattr(usage, "completion_tokens", None),
        "total_tokens": getattr(usage, "total_tokens", None),
    }


def _is_suspicious(finish_reason: Optional[str], usage: dict) -> bool:
    if finish_reason in SUSPICIOUS_FINISH_REASONS:
        return True
    completion_tokens = usage.get("completion_tokens") or 0
    if isinstance(completion_tokens, int) and completion_tokens < SUSPICIOUS_MAX_TOKENS:
        return True
    return False


def _build_response_payload(
    kwargs: dict,
    response_obj: Any,
    start_time: datetime,
    end_time: datetime,
    status: str,
) -> dict:
    requested_model = kwargs.get("model")
    actual_model = _resolve_actual_model(kwargs, response_obj)
    provider = _resolve_provider(kwargs, response_obj)
    finish_reason = _resolve_finish_reason(response_obj)
    usage = _resolve_usage(response_obj)
    duration_ms = _duration_ms(start_time, end_time)

    return {
        "event": "litellm.response",
        "status": status,
        "requested_model": requested_model,
        "actual_model": actual_model,
        "provider": provider,
        "finish_reason": finish_reason,
        "usage": usage,
        "suspicious": _is_suspicious(finish_reason, usage),
        "duration_ms": duration_ms,
        "user": kwargs.get("user", "?"),
    }


def _duration_ms(start_time: datetime, end_time: datetime) -> Optional[float]:
    try:
        return (end_time - start_time).total_seconds() * 1000
    except Exception:
        return None


try:
    from litellm.proxy.proxy_server import app as _proxy_app

    _proxy_app.add_middleware(RateLimitMiddleware)
    _proxy_app.add_middleware(StripReasoningMiddleware)
    logger.info("RateLimitMiddleware + StripReasoningMiddleware registered on LiteLLM proxy")
except Exception:
    logger.warning("RateLimitMiddleware could not be registered — will use default error messages")


def patch_reset_budget_job():
    """Fix Prisma MissingRequiredValueError crash when budget_limits is null."""
    _MissingRequiredValueError = None
    try:
        from prisma.errors import MissingRequiredValueError
        _MissingRequiredValueError = MissingRequiredValueError
    except ImportError:
        pass

    try:
        from litellm.proxy.common_utils import reset_budget_job
        from litellm.proxy.common_utils.reset_budget_job import (
            _reset_team_budget,
        )
        original_fn = reset_budget_job.reset_budget_windows

        async def patched_reset_budget_windows(**kwargs):
            prisma_client = kwargs.get("prisma_client")
            if prisma_client is None:
                return await original_fn(**kwargs)
            try:
                return await original_fn(**kwargs)
            except Exception as e:
                err_str = str(e)
                is_budget_limits_error = (
                    isinstance(e, _MissingRequiredValueError) if _MissingRequiredValueError else False
                ) or (
                    "budget_limits" in err_str
                    and "not" in err_str
                    and "null" in err_str.lower()
                )
                if is_budget_limits_error:
                    logger.warning(
                        "budget_limits.not:null Prisma error caught — attempting fallback query"
                    )
                    try:
                        all_teams = await prisma_client.db.litellm_teamtable.find_many()
                        teams_with_budgets = [
                            t for t in all_teams if t.budget_limits is not None
                        ]
                        if not teams_with_budgets:
                            return
                        for team in teams_with_budgets:
                            await _reset_team_budget(team)
                        return
                    except Exception as fallback_err:
                        logger.error(
                            f"budget_limits fallback also failed: {fallback_err}"
                        )
                        raise
                raise

        reset_budget_job.reset_budget_windows = patched_reset_budget_windows
        logger.info("reset_budget_job patched for null budget_limits")
    except ImportError:
        logger.warning("reset_budget_job not found — skipping patch")
    except Exception as e:
        logger.error(f"Failed to patch reset_budget_job: {e}")


patch_reset_budget_job()


def patch_litellm_completion_strip_reasoning():
    """Monkey-patch litellm.completion / acompletion to strip reasoning_* fields from messages.

    The ASGI StripReasoningMiddleware may not reliably intercept the request body
    depending on how LiteLLM's Starlette app is constructed. Patching the
    completion functions directly guarantees the strip runs inside LiteLLM's
    process, before routing to any provider (Mistral, OpenRouter, etc.).
    """
    try:
        import litellm
    except ImportError:
        logger.warning("litellm not importable — skipping completion patch")
        return

    original_completion = getattr(litellm, "completion", None)
    original_acompletion = getattr(litellm, "acompletion", None)

    if original_completion is None and original_acompletion is None:
        logger.warning("litellm.completion/acompletion not found — skipping completion patch")
        return

    def _strip_messages(kwargs: dict) -> bool:
        messages = kwargs.get("messages")
        if not isinstance(messages, list):
            return False
        changed = False
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            for field in REASONING_FIELDS_TO_STRIP:
                if field in msg:
                    del msg[field]
                    changed = True
        if changed:
            logger.info("stripped reasoning fields from %d messages (completion patch)", len(messages))
        return changed

    if original_completion is not None:
        def patched_completion(*args, **kwargs):
            _strip_messages(kwargs)
            return original_completion(*args, **kwargs)
        litellm.completion = patched_completion

    if original_acompletion is not None:
        async def patched_acompletion(*args, **kwargs):
            _strip_messages(kwargs)
            return await original_acompletion(*args, **kwargs)
        litellm.acompletion = patched_acompletion

    logger.info("litellm.completion + acompletion patched to strip reasoning fields")


# ---------------------------------------------------------------------------
# CustomLogger entry point — this is what LiteLLM loads via callbacks config.
# All module-level code above (middleware registration, monkey-patches) runs
# as a side effect of the import triggered by get_instance_fn.
# ---------------------------------------------------------------------------
try:
    from litellm.integrations.custom_logger import CustomLogger

    class M3LLMHandler(CustomLogger):
        """LiteLLM callback handler for m3llm.

        Logs structured response metadata (finish_reason, usage, suspicious
        truncation flag, actual_model, provider, duration) for observability.
        Module-level code (middleware + monkey-patches) runs as an import side
        effect; this class provides the per-request logging LiteLLM invokes.
        """

        async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
            try:
                payload = _build_response_payload(
                    kwargs=kwargs,
                    response_obj=response_obj,
                    start_time=start_time,
                    end_time=end_time,
                    status="success",
                )
                logger.info(json.dumps(payload, ensure_ascii=False, default=str))
            except Exception as e:
                logger.warning("failed to log success event: %s", e)

        async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
            try:
                payload = _build_response_payload(
                    kwargs=kwargs,
                    response_obj=None,
                    start_time=start_time,
                    end_time=end_time,
                    status="failure",
                )
                payload["error"] = str(response_obj)[:500] if response_obj else None
                logger.warning(json.dumps(payload, ensure_ascii=False, default=str))
            except Exception as e:
                logger.warning("failed to log failure event: %s", e)

    m3llm_handler = M3LLMHandler()
    logger.info("M3LLMHandler instance created for LiteLLM callbacks loading")
except ImportError:
    logger.warning("litellm not importable — M3LLMHandler not created (module-level patches still apply)")


patch_litellm_completion_strip_reasoning()
