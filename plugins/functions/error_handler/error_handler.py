"""
Error Handler - Transforme les erreurs API en messages conviviaux
Version: 1.0.0
Description: Intercepte les erreurs de l'API et les réécrit en messages conviviaux en arabe/français

Valves:
  - rate_limit_message: Message pour les erreurs de rate limit (défaut: message bilingue)
  - generic_error_message: Message pour les autres erreurs (défaut: message générique)

Author: M3LLM Team
"""

import re
from typing import Any, Generator, Iterator, Union, List, Optional
from pydantic import BaseModel, Field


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


def _is_bad_request_error(text: str) -> bool:
    """Détecte les erreurs 400 / extra_forbidden remontées par les fournisseurs."""
    for pattern in BAD_REQUEST_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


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

class Pipe:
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
        self.type = "manifold"
        self.toggle = True
        self.valves = self.Valves()

    def pipes(self) -> List[dict]:
        return [
            {
                "id": "error-handler",
                "name": "Error-Handler",
                "description": "Transforme les erreurs API en messages conviviaux",
            }
        ]

    def _is_rate_limit_error(self, text: str) -> bool:
        """Détecte si le texte est une erreur de rate limit"""
        text_lower = text.lower()
        for pattern in RATE_LIMIT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _is_provider_unavailable_error(self, text: str) -> bool:
        """Détecte si le texte est une erreur de disponibilité du fournisseur"""
        for pattern in PROVIDER_UNAVAILABLE_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _format_error_message(self, error_text: str) -> str:
        """Formate le message d'erreur approprié"""
        if self._is_rate_limit_error(error_text):
            msg = self.valves.rate_limit_message
            reset_match = re.search(RESET_TIME_PATTERN, error_text, re.IGNORECASE)
            if reset_match:
                reset_time = reset_match.group(1).strip()
                msg = f"{msg}\n\n⏰ Disponible à {reset_time} / Available at {reset_time}"
            return msg
        if self._is_provider_unavailable_error(error_text):
            return self.valves.provider_unavailable_message
        return self.valves.generic_error_message

    def pipe(
        self,
        body: dict,
        __user__: dict,
        __event_emitter__=None,
        __messages__=None
    ) -> Union[str, dict, Generator, Iterator]:
        """
        Pipe principal - traite les requêtes et intercepte les erreurs.
        Pour une implémentation complète, ce pipe doit être utilisé comme
        modèle avec un backend qui génère les erreurs.
        """
        return {
            "status": "ready",
            "message": "Error Handler est prêt. Utilisez-le comme filtre de réponse."
        }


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
        text_lower = text.lower()
        for pattern in RATE_LIMIT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _is_provider_unavailable_error(self, text: str) -> bool:
        for pattern in PROVIDER_UNAVAILABLE_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _is_error_response(self, text: str) -> bool:
        """Check if response looks like an error"""
        text_lower = text.lower()
        for pattern in self.ERROR_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _is_bad_request_error(self, text: str) -> bool:
        return _is_bad_request_error(text)

    def _format_error_message(self, error_text: str) -> str:
        if self._is_rate_limit_error(error_text):
            msg = self.valves.rate_limit_message
            reset_match = re.search(RESET_TIME_PATTERN, error_text, re.IGNORECASE)
            if reset_match:
                reset_time = reset_match.group(1).strip()
                msg = f"{msg}\n\n⏰ Disponible à {reset_time} / Available at {reset_time}"
            return msg
        if self._is_provider_unavailable_error(error_text):
            return self.valves.provider_unavailable_message
        return self.valves.generic_error_message

    def _transform_error_body(self, body: dict) -> dict:
        """Transforme les erreurs au format {'error': {'message': '...'}}"""
        error = body.get("error")
        if isinstance(error, dict):
            msg = error.get("message", "")
            if msg and (self._is_rate_limit_error(msg) or self._is_provider_unavailable_error(msg) or self._is_error_response(msg)):
                formatted = self._format_error_message(msg)
                body = dict(body)
                body["error"] = dict(error)
                body["error"]["message"] = formatted
        elif isinstance(error, str):
            if self._is_rate_limit_error(error) or self._is_provider_unavailable_error(error) or self._is_error_response(error):
                formatted = self._format_error_message(error)
                body = dict(body)
                body["error"] = formatted
        return body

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
        text_lower = text.lower()
        for pattern in RATE_LIMIT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _is_provider_unavailable_error(self, text: str) -> bool:
        for pattern in PROVIDER_UNAVAILABLE_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _is_error_response(self, text: str) -> bool:
        text_lower = text.lower()
        for pattern in self.ERROR_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _is_bad_request_error(self, text: str) -> bool:
        return _is_bad_request_error(text)

    def _extract_content(self, message: dict) -> str:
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

    def _format_error_message(self, error_text: str) -> str:
        if self._is_rate_limit_error(error_text):
            msg = self.valves.rate_limit_message
            reset_match = re.search(RESET_TIME_PATTERN, error_text, re.IGNORECASE)
            if reset_match:
                reset_time = reset_match.group(1).strip()
                msg = f"{msg}\n\n⏰ Disponible à {reset_time} / Available at {reset_time}"
            return msg
        if self._is_provider_unavailable_error(error_text):
            return self.valves.provider_unavailable_message
        return self.valves.generic_error_message

    def _transform_error_body(self, body: dict) -> dict:
        """Transforme les erreurs au format {'error': {'message': '...'}}"""
        error = body.get("error")
        if isinstance(error, dict):
            msg = error.get("message", "")
            if msg and (self._is_rate_limit_error(msg) or self._is_provider_unavailable_error(msg) or self._is_error_response(msg)):
                formatted = self._format_error_message(msg)
                body = dict(body)
                body["error"] = dict(error)
                body["error"]["message"] = formatted
        elif isinstance(error, str):
            if self._is_rate_limit_error(error) or self._is_provider_unavailable_error(error) or self._is_error_response(error):
                formatted = self._format_error_message(error)
                body = dict(body)
                body["error"] = formatted
        return body

    def _transform_choices(self, body: dict) -> dict:
        choices = body.get("choices", [])
        if not choices:
            return body

        for choice in choices:
            msg = choice.get("message") or choice.get("delta") or {}
            content = self._extract_content(msg)
            if content:
                formatted = self._format_error_message(content)
                if self._is_rate_limit_error(content):
                    msg["content"] = formatted
                elif self._is_provider_unavailable_error(content):
                    msg["content"] = formatted
                elif self._is_error_response(content):
                    msg["content"] = formatted
        return body

    async def inlet(self, body: dict, __user__: Optional[dict] = None,
                    __metadata__: Optional[dict] = None) -> dict:
        return strip_reasoning_fields(body)

    async def stream(self, event: dict,
                     __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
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
