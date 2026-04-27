from __future__ import annotations

from app.core.config import settings
from app.services.ai_engine.base import AIProvider, CompletionResult


class CustomOpenAIProvider(AIProvider):
    """Any OpenAI-compatible endpoint: Together, OpenRouter, local Ollama, vLLM, etc."""

    name = "custom"
    tier = "free"  # treated as free by default; can be overridden in env
    default_model = ""

    def is_configured(self) -> bool:
        return bool(settings.custom_openai_base_url and settings.custom_openai_api_key)

    def complete(
        self,
        *,
        system: str,
        user: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> CompletionResult:
        from openai import OpenAI

        client = OpenAI(
            api_key=settings.custom_openai_api_key,
            base_url=settings.custom_openai_base_url,
        )
        chosen = model or settings.custom_openai_model or "gpt-3.5-turbo"
        response = client.chat.completions.create(
            model=chosen,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        text = response.choices[0].message.content or ""
        usage = response.usage
        return CompletionResult(
            text=text,
            provider=self.name,
            model=chosen,
            tokens_in=getattr(usage, "prompt_tokens", 0) or 0,
            tokens_out=getattr(usage, "completion_tokens", 0) or 0,
        )
