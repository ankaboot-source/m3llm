"""
Error Handler - Transforme les erreurs API en messages conviviaux
Version: 1.0.0
Description: Intercepte les erreurs de l'API et les réécrit en messages conviviaux en arabe/français

Valves:
  - rate_limit_message: Message pour les erreurs de rate limit (défaut: message bilingue)
  - generic_error_message: Message pour les autres erreurs (défaut: message générique)

Author: M3LLM Team
"""

# ruff: noqa: UP045, BLE001, S110, RUF012, RUF019
# ^ Inherited from VERBATIM-moved legacy code: OWUI Optional[...] dunder
#   signatures, best-effort try/except-pass guards, mutable class-attribute
#   defaults, and the key-check-before-access idiom. Task 3 moves code
#   UNCHANGED by design (issue #244 P1.2 / AC-3).

import os as _os
import sys as _sys
from typing import Optional

from pydantic import BaseModel, Field

# The kernel lives beside this shell. OpenWebUI loads this file standalone
# (spec_from_file_location), pytest imports it as a package module — make
# the kernel import work in every loading style.
_KERNEL_DIR = _os.path.dirname(_os.path.abspath(__file__))
if _KERNEL_DIR not in _sys.path:
    _sys.path.insert(0, _KERNEL_DIR)

from error_handler_kernel import (
    BAD_REQUEST_PATTERNS,
    ERROR_PATTERNS,
    GENERIC_ERROR_MESSAGE,
    PROVIDER_UNAVAILABLE_MESSAGE,
    PROVIDER_UNAVAILABLE_PATTERNS,
    RATE_LIMIT_MESSAGE,
    RATE_LIMIT_PATTERNS,
    REASONING_FIELDS_TO_STRIP,
    RESET_TIME_PATTERN,
    extract_content,
    format_error_message,
    is_bad_request_error,
    is_error_response,
    is_provider_unavailable_error,
    is_rate_limit_error,
    strip_reasoning_fields,
    transform_choices,
    transform_error_body,
)

# Underscore aliases — moved names re-exported under their legacy private
# names so internal call sites and existing tests keep working.
_is_rate_limit_error = is_rate_limit_error
_is_provider_unavailable_error = is_provider_unavailable_error
_is_error_response = is_error_response
_is_bad_request_error = is_bad_request_error

# Public API preserved 1:1 from the pre-extraction plugin (issue #244
# Task 3): every moved name stays importable from this shell.
__all__ = [
    "BAD_REQUEST_PATTERNS",
    "ERROR_PATTERNS",
    "GENERIC_ERROR_MESSAGE",
    "PROVIDER_UNAVAILABLE_MESSAGE",
    "PROVIDER_UNAVAILABLE_PATTERNS",
    "RATE_LIMIT_MESSAGE",
    "RATE_LIMIT_PATTERNS",
    "REASONING_FIELDS_TO_STRIP",
    "RESET_TIME_PATTERN",
    "Filter",
    "Inlet",
    "extract_content",
    "format_error_message",
    "is_bad_request_error",
    "is_error_response",
    "is_provider_unavailable_error",
    "is_rate_limit_error",
    "strip_reasoning_fields",
    "transform_choices",
    "transform_error_body",
]

class Inlet:
    """Inlet pour transformer les erreurs dans les réponses du pipeline"""

    class Valves(BaseModel):
        rate_limit_message: str = Field(
            default=RATE_LIMIT_MESSAGE,
            description="Message à afficher lors d'une erreur de rate limit"
        )
        provider_unavailable_message: str = Field(
            default=PROVIDER_UNAVAILABLE_MESSAGE,
            description="Message à afficher lors d'une erreur de disponibilité du fournisseur"
        )
        generic_error_message: str = Field(
            default=GENERIC_ERROR_MESSAGE,
            description="Message à afficher pour les autres erreurs"
        )

    def __init__(self):
        self.toggle = True
        self.valves = self.Valves()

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

    def _is_rate_limit_error(self, text: str) -> bool:
        return is_rate_limit_error(text)

    def _is_provider_unavailable_error(self, text: str) -> bool:
        return is_provider_unavailable_error(text)

    def _is_error_response(self, text: str) -> bool:
        return is_error_response(text)

    def _is_bad_request_error(self, text: str) -> bool:
        return is_bad_request_error(text)

    def _format_error_message(self, error_text: str) -> str:
        return format_error_message(error_text, self.valves)

    def _transform_error_body(self, body: dict) -> dict:
        """Transforme les erreurs au format {'error': {'message': '...'}}"""
        return transform_error_body(body, self.valves)

    def inlet(self, body: dict, __user__: Optional[dict] = None, __event_emitter__=None) -> dict:
        """Inlet - transforme les messages avant l'envoi au modèle"""
        return strip_reasoning_fields(body)

    def _emit_enriched_events_sync(self, error_type: str, formatted_msg: str, __event_emitter__=None):
        """Version synchrone pour Inlet.outlet (non-async)"""
        if not __event_emitter__:
            return
        try:
            __event_emitter__({
                "type": "execute",
                "data": {
                    "code": """
                        (function() {
                            const audio = new Audio('/audio/error.mp3');
                            audio.volume = 0.6;
                            audio.play().catch(function(){});
                        })();
                    """
                }
            })
            short_msg = formatted_msg.split('\n')[0][:120]
            __event_emitter__({
                "type": "notification",
                "data": {
                    "type": "error",
                    "content": short_msg
                }
            })
            __event_emitter__({
                "type": "status",
                "data": {
                    "description": f"Erreur : {error_type}",
                    "done": True,
                    "hidden": False
                }
            })
        except Exception:
            pass

    def outlet(
        self,
        body: dict,
        __user__: Optional[dict] = None,
        __event_emitter__=None,
        __response__=None
    ) -> dict:
        """Outlet - intercepte la réponse et transforme les erreurs"""
        if "error" in body:
            error = body.get("error")
            if isinstance(error, dict):
                msg = error.get("message", "")
            elif isinstance(error, str):
                msg = error
            else:
                msg = ""
            if msg and (self._is_rate_limit_error(msg) or self._is_provider_unavailable_error(msg) or self._is_error_response(msg)):
                formatted = self._format_error_message(msg)
                if self._is_rate_limit_error(msg):
                    error_type = "Limite atteinte"
                elif self._is_provider_unavailable_error(msg):
                    error_type = "Service indisponible"
                else:
                    error_type = "Erreur"
                self._emit_enriched_events_sync(error_type, formatted, __event_emitter__)
            body = self._transform_error_body(body)
            return body

        if __response__ is None:
            return body

        response_text = ""
        if isinstance(__response__, str):
            response_text = __response__
        elif isinstance(__response__, dict):
            response_text = str(__response__.get("content", ""))

        if response_text:
            formatted = self._format_error_message(response_text)
            if formatted != self.valves.generic_error_message or self._is_error_response(response_text):
                if self._is_rate_limit_error(response_text):
                    self._emit_enriched_events_sync("Limite atteinte", formatted, __event_emitter__)
                    return {"content": formatted}
                elif self._is_provider_unavailable_error(response_text):
                    self._emit_enriched_events_sync("Service indisponible", formatted, __event_emitter__)
                    return {"content": formatted}
                elif self._is_error_response(response_text):
                    self._emit_enriched_events_sync("Erreur", formatted, __event_emitter__)
                    return {"content": formatted}

        return body


class Filter:
    """Filtre OpenWebUI compatible - intercepte les réponses et transforme les erreurs"""

    class Valves(BaseModel):
        rate_limit_message: str = Field(
            default=RATE_LIMIT_MESSAGE,
            description="Message à afficher lors d'une erreur de rate limit"
        )
        provider_unavailable_message: str = Field(
            default=PROVIDER_UNAVAILABLE_MESSAGE,
            description="Message à afficher lors d'une erreur de disponibilité du fournisseur"
        )
        generic_error_message: str = Field(
            default=GENERIC_ERROR_MESSAGE,
            description="Message à afficher pour les autres erreurs"
        )

    def __init__(self):
        self.toggle = True
        self.valves = self.Valves()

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

    def _is_rate_limit_error(self, text: str) -> bool:
        return is_rate_limit_error(text)

    def _is_provider_unavailable_error(self, text: str) -> bool:
        return is_provider_unavailable_error(text)

    def _is_error_response(self, text: str) -> bool:
        return is_error_response(text)

    def _is_bad_request_error(self, text: str) -> bool:
        return is_bad_request_error(text)

    def _format_error_message(self, error_text: str) -> str:
        return format_error_message(error_text, self.valves)

    def _transform_error_body(self, body: dict) -> dict:
        """Transforme les erreurs au format {'error': {'message': '...'}}"""
        return transform_error_body(body, self.valves)

    def _extract_content(self, message: dict) -> str:
        return extract_content(message)

    def _transform_choices(self, body: dict) -> dict:
        return transform_choices(body, self.valves)

    async def inlet(self, body: dict, __user__: Optional[dict] = None,
                    __metadata__: Optional[dict] = None) -> dict:
        return strip_reasoning_fields(body)

    async def stream(self, event: dict,
                     __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None,
                     __event_emitter__=None) -> dict:
        """Stream - intercepte les chunks d'erreur mid-stream (SSE).

        Les erreurs mid-stream (MidStreamFallbackError, RateLimitError, ...)
        arrivent comme des chunks SSE sans ``choices`` mais avec une clé
        ``error``. OpenWebUI les persiste et les émet au frontend avant que
        ``outlet`` ne puisse les intercepter. On les réécrit ici.
        """
        error = event.get("error")
        if not error:
            return event

        # Extraire le message d'erreur (dict ou string)
        if isinstance(error, dict):
            msg = error.get("message", "") or error.get("detail", "")
        elif isinstance(error, str):
            msg = error
        else:
            return event

        if not msg:
            return event

        # Classifier et reformater
        if self._is_rate_limit_error(msg):
            error_type = "Limite atteinte"
            formatted = self._format_error_message(msg)
        elif self._is_provider_unavailable_error(msg):
            error_type = "Service indisponible"
            formatted = self._format_error_message(msg)
        elif self._is_bad_request_error(msg):
            error_type = "Requête invalide"
            formatted = self._format_error_message(msg)
        elif self._is_error_response(msg):
            error_type = "Erreur"
            formatted = self._format_error_message(msg)
        else:
            return event

        # Réécrire l'erreur dans l'event
        event = dict(event)
        if isinstance(error, dict):
            event["error"] = dict(error)
            event["error"]["message"] = formatted
        else:
            event["error"] = formatted

        # Emettre les événements enrichis (son + notification + status)
        await self._emit_enriched_events(error_type, formatted, __event_emitter__)

        return event

    async def _emit_enriched_events(self, error_type: str, formatted_msg: str, __event_emitter__=None):
        """Emet le son d'erreur, une notification et un status enrichi"""
        if not __event_emitter__:
            return

        try:
            # 1. Son d'erreur via event execute (fire-and-forget)
            await __event_emitter__({
                "type": "execute",
                "data": {
                    "code": """
                        (function() {
                            const audio = new Audio('/audio/error.mp3');
                            audio.volume = 0.6;
                            audio.play().catch(function(){});
                        })();
                    """
                }
            })

            # 2. Notification toast
            short_msg = formatted_msg.split('\n')[0][:120]
            await __event_emitter__({
                "type": "notification",
                "data": {
                    "type": "error",
                    "content": short_msg
                }
            })

            # 3. Status enrichi
            await __event_emitter__({
                "type": "status",
                "data": {
                    "description": f"Erreur : {error_type}",
                    "done": True,
                    "hidden": False
                }
            })
        except Exception:
            pass

    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None, __event_emitter__=None) -> dict:
        error_detected = False
        error_type = "Générique"
        formatted_msg = ""

        # 1. Erreurs au format {"error": {"message": "..."}}
        if "error" in body:
            error = body.get("error")
            if isinstance(error, dict):
                msg = error.get("message", "")
            elif isinstance(error, str):
                msg = error
            else:
                msg = ""
            if msg:
                error_detected = True
                if self._is_rate_limit_error(msg):
                    error_type = "Limite atteinte"
                elif self._is_provider_unavailable_error(msg):
                    error_type = "Service indisponible"
                elif self._is_bad_request_error(msg):
                    error_type = "Requête invalide"
                else:
                    error_type = "Erreur"
                formatted_msg = self._format_error_message(msg)
            body = self._transform_error_body(body)
            if error_detected:
                await self._emit_enriched_events(error_type, formatted_msg, __event_emitter__)
            return body

        # 2. Erreurs dans les choices (streaming / batch)
        if "choices" in body and body["choices"]:
            for choice in body["choices"]:
                msg = choice.get("message") or choice.get("delta") or {}
                content = self._extract_content(msg)
                if content:
                    if self._is_rate_limit_error(content):
                        error_detected = True
                        error_type = "Limite atteinte"
                        formatted_msg = self._format_error_message(content)
                        msg["content"] = formatted_msg
                    elif self._is_provider_unavailable_error(content):
                        error_detected = True
                        error_type = "Service indisponible"
                        formatted_msg = self._format_error_message(content)
                        msg["content"] = formatted_msg
                    elif self._is_error_response(content):
                        error_detected = True
                        error_type = "Erreur"
                        formatted_msg = self._format_error_message(content)
                        msg["content"] = formatted_msg
            if error_detected:
                await self._emit_enriched_events(error_type, formatted_msg, __event_emitter__)
            return body

        # 3. Erreurs dans messages
        messages = body.get("messages", [])
        if messages:
            for msg in messages:
                if msg.get("role") != "assistant":
                    continue
                content = self._extract_content(msg)
                if content:
                    if self._is_rate_limit_error(content):
                        error_detected = True
                        error_type = "Limite atteinte"
                        formatted_msg = self._format_error_message(content)
                        msg["content"] = formatted_msg
                    elif self._is_provider_unavailable_error(content):
                        error_detected = True
                        error_type = "Service indisponible"
                        formatted_msg = self._format_error_message(content)
                        msg["content"] = formatted_msg
                    elif self._is_error_response(content):
                        error_detected = True
                        error_type = "Erreur"
                        formatted_msg = self._format_error_message(content)
                        msg["content"] = formatted_msg
            if error_detected:
                await self._emit_enriched_events(error_type, formatted_msg, __event_emitter__)
            return body

        return body
