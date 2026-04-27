from __future__ import annotations

from app.core.config import settings
from app.services.ai_engine.base import AIProvider, CompletionResult


class OpenAIProvider(AIProvider):
    name = "openai"
    tier = "paid"
    default_model = "gpt-4o"

    def is_configured(self) -> bool:
        return bool(settings.openai_api_key)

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

        client = OpenAI(api_key=settings.openai_api_key)
        chosen = model or self.default_model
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
