from __future__ import annotations

from functools import lru_cache

from loguru import logger

from app.core.config import settings
from app.services.ai_engine.anthropic_provider import AnthropicProvider
from app.services.ai_engine.base import AIProvider, CompletionResult, ProviderTier
from app.services.ai_engine.cerebras_provider import CerebrasProvider
from app.services.ai_engine.custom_openai_provider import CustomOpenAIProvider
from app.services.ai_engine.gemini_provider import GeminiProvider
from app.services.ai_engine.groq_provider import GroqProvider
from app.services.ai_engine.openai_provider import OpenAIProvider


class NoProviderAvailableError(RuntimeError):
    """Raised when no AI provider is configured for the current mode."""


class AIEngine:
    """Routes completion requests across configured providers with fallback."""

    # Order matters: better quality first, free tier last for "auto" mode.
    _PAID_ORDER: list[type[AIProvider]] = [AnthropicProvider, OpenAIProvider]
    _FREE_ORDER: list[type[AIProvider]] = [
        GeminiProvider,
        CerebrasProvider,
        GroqProvider,
        CustomOpenAIProvider,
    ]

    def __init__(self) -> None:
        self._providers_by_tier: dict[ProviderTier, list[AIProvider]] = {
            "paid": [cls() for cls in self._PAID_ORDER],
            "free": [cls() for cls in self._FREE_ORDER],
        }

    def configured_providers(self, tier: ProviderTier | None = None) -> list[AIProvider]:
        if tier is None:
            return [p for tier_list in self._providers_by_tier.values() for p in tier_list if p.is_configured()]
        return [p for p in self._providers_by_tier[tier] if p.is_configured()]

    def _resolve_order(self, mode_override: str | None = None) -> list[AIProvider]:
        mode = mode_override or settings.ai_mode
        if mode == "paid":
            return self.configured_providers("paid")
        if mode == "free":
            return self.configured_providers("free")
        # auto: prefer paid, fall back to free
        return self.configured_providers("paid") + self.configured_providers("free")

    def complete(
        self,
        *,
        system: str,
        user: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        mode_override: str | None = None,
    ) -> CompletionResult:
        providers = self._resolve_order(mode_override)
        if not providers:
            raise NoProviderAvailableError(
                f"No AI providers configured for mode={mode_override or settings.ai_mode}. "
                "Set at least one of ANTHROPIC_API_KEY / OPENAI_API_KEY / "
                "GROQ_API_KEY / GEMINI_API_KEY / CUSTOM_OPENAI_* in .env"
            )
        last_error: Exception | None = None
        for provider in providers:
            try:
                logger.info(
                    "ai_engine.complete provider={} model={}",
                    provider.name,
                    model or provider.default_model,
                )
                return provider.complete(
                    system=system,
                    user=user,
                    model=model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            except Exception as exc:  # noqa: BLE001 — we deliberately fall through to next provider
                logger.warning("ai_engine provider {} failed: {}", provider.name, exc)
                last_error = exc
        assert last_error is not None
        raise last_error


@lru_cache(maxsize=1)
def get_ai_engine() -> AIEngine:
    return AIEngine()
