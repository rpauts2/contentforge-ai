from __future__ import annotations

from app.core.config import settings
from app.services.ai_engine.base import AIProvider, CompletionResult


class AnthropicProvider(AIProvider):
    name = "anthropic"
    tier = "paid"
    default_model = "claude-3-5-sonnet-latest"

    def is_configured(self) -> bool:
        return bool(settings.anthropic_api_key)

    def complete(
        self,
        *,
        system: str,
        user: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> CompletionResult:
        from anthropic import Anthropic

        client = Anthropic(api_key=settings.anthropic_api_key)
        chosen = model or self.default_model
        response = client.messages.create(
            model=chosen,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(block.text for block in response.content if block.type == "text")
        return CompletionResult(
            text=text,
            provider=self.name,
            model=chosen,
            tokens_in=getattr(response.usage, "input_tokens", 0) or 0,
            tokens_out=getattr(response.usage, "output_tokens", 0) or 0,
        )
