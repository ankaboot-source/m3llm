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


RATE_LIMIT_MESSAGE = "Désolé, ma journée de travail avec vous est terminée pour aujourd'hui. Revenez demain ou souscrivez à l'offre Privilège.\n\nسَمْحْنِي كَمِلْتِ الْخِدْمَة مَعَاكِ لْيَوْم، ارْجَعْ غَدًا واخْتَر فِي عَرْض الْبَرِيلِيج."

GENERIC_ERROR_MESSAGE = "Désolé, je ne vais pas pouvoir continuer cette conversation.\n\nسَمْحْنِي، مَا نِجْمِش نْكَمْل مَعَاك فِي هَادِي الْمُحَادَثَة."

PROVIDER_UNAVAILABLE_MESSAGE = "Désolé, la machine à café est en panne. Laissez-moi essayer une autre machine...\n\nسَمْحْنِي، الْمَاكِينَة مَاخْدَمْتِش خَلِّينِي نْجَرِّب مَاكِينَة أُخْرَى..."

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
    ) -> Union[str, Generator, Iterator]:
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

    def inlet(self, body: dict, __user__: dict = None, __event_emitter__=None) -> dict:
        """Inlet - transforme les messages avant l'envoi au modèle"""
        return body

    def outlet(
        self,
        body: dict,
        __user__: dict = None,
        __event_emitter__=None,
        __response__=None
    ) -> dict:
        """Outlet - intercepte la réponse et transforme les erreurs"""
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
                    if __event_emitter__:
                        __event_emitter__(
                            {
                                "type": "message",
                                "data": {"content": formatted}
                            }
                        )
                    return {"content": formatted}
                elif self._is_provider_unavailable_error(response_text):
                    return {"content": formatted}
                elif self._is_error_response(response_text):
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
        return body

    async def stream(self, event: dict,
                     __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        return event

    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        if "choices" in body and body["choices"]:
            return self._transform_choices(body)

        messages = body.get("messages", [])
        if messages:
            for msg in messages:
                if msg.get("role") != "assistant":
                    continue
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
                    if __event_emitter__:
                        __event_emitter__(
                            {
                                "type": "message",
                                "data": {"content": formatted}
                            }
                        )
                    return {"content": formatted}
                elif self._is_provider_unavailable_error(response_text):
                    return {"content": formatted}
                elif self._is_error_response(response_text):
                    return {"content": formatted}

        return body
