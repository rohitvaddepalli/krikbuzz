from __future__ import annotations

import asyncio
import json
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Deterministic blocklist for targeted abuse, slurs, threats, and hate speech.
# Ordinary cricket rivalry ("terrible bowling", "India will crush them") is NOT blocked.
_BLOCKED_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(kill\s+yourself|kys|i\s+will\s+kill\s+you|die\s+you)\b", re.IGNORECASE),
    re.compile(r"\b(fuck\s+you|motherfucker|asshole|bitch|bastard|cunt|retard|faggot|nigger)\b", re.IGNORECASE),
    re.compile(r"\b(go\s+die|shoot\s+him|bomb\s+the\s+stadium)\b", re.IGNORECASE),
]


@dataclass(frozen=True)
class ModerationDecision:
    allowed: bool
    reason: str | None = None
    provider: str = "deterministic"


def deterministic_moderate(text: str) -> ModerationDecision:
    for pattern in _BLOCKED_PATTERNS:
        if pattern.search(text):
            return ModerationDecision(
                allowed=False,
                reason="Message contains abusive or prohibited language",
                provider="deterministic",
            )
    return ModerationDecision(allowed=True, reason=None, provider="deterministic")


class AIProvider(ABC):
    """Provider-agnostic interface for commentary, moderation, and phrasing."""

    name: str = "base"

    @abstractmethod
    async def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float = 5.0,
    ) -> str:
        """Generate plain text completion."""

    @abstractmethod
    async def moderate_text(
        self,
        *,
        text: str,
        timeout_seconds: float = 5.0,
    ) -> ModerationDecision:
        """Classify message safety for fan chat."""


class FallbackAIProvider(AIProvider):
    """Used when no Gemini API key is configured."""

    name = "fallback"

    async def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float = 5.0,
    ) -> str:
        raise RuntimeError("No external AI provider configured")

    async def moderate_text(
        self,
        *,
        text: str,
        timeout_seconds: float = 5.0,
    ) -> ModerationDecision:
        return deterministic_moderate(text)


class GeminiProvider(AIProvider):
    """Google Gemini adapter using the official google-genai SDK."""

    name = "gemini"

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            from google import genai  # type: ignore[import-untyped]

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    async def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float = 5.0,
    ) -> str:
        client = self._get_client()

        def _call() -> str:
            from google.genai import types  # type: ignore[import-untyped]

            response = client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.2,
                    max_output_tokens=160,
                ),
            )
            return (response.text or "").strip()

        return await asyncio.wait_for(asyncio.to_thread(_call), timeout=timeout_seconds)

    async def moderate_text(
        self,
        *,
        text: str,
        timeout_seconds: float = 5.0,
    ) -> ModerationDecision:
        det = deterministic_moderate(text)
        if not det.allowed:
            return det

        system_prompt = (
            "You are a chat moderator for a live cricket match centre. "
            "Reply ONLY with a JSON object: {\"allowed\": true/false, \"reason\": \"short reason or null\"}. "
            "Reject targeted harassment, hate speech, threats of violence, slurs, or severe personal attacks. "
            "Allow ordinary cricket rivalry, criticism of players/teams, disappointment, and enthusiastic banter."
        )
        raw = await self.generate_text(
            system_prompt=system_prompt,
            user_prompt=f"Message to moderate:\n{text}",
            timeout_seconds=timeout_seconds,
        )
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
        try:
            data = json.loads(cleaned)
            allowed = bool(data.get("allowed", False))
            reason = data.get("reason")
            return ModerationDecision(
                allowed=allowed,
                reason=str(reason)[:120] if reason else None,
                provider=self.name,
            )
        except Exception as exc:
            logger.warning("Malformed moderation JSON from Gemini", extra={"error": str(exc)})
            raise RuntimeError("Malformed moderation response") from exc


def get_ai_provider() -> AIProvider:
    settings = get_settings()
    api_key = settings.effective_ai_api_key
    if settings.ai_provider.lower() == "gemini" and api_key:
        return GeminiProvider(api_key=api_key, model=settings.effective_ai_model)
    return FallbackAIProvider()
