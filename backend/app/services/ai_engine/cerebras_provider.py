from __future__ import annotations

import httpx

from app.core.config import settings
from app.services.ai_engine.base import AIProvider, CompletionResult


class CerebrasProvider(AIProvider):
    """Cerebras Cloud — OpenAI-compatible chat completions API.

    Very fast inference (Llama 3.1 70B / 8B), free tier ~1M tokens/day.
    Useful as a Groq alternative: same latency/cost profile, but not
    geoblocked from Russia.

    https://cloud.cerebras.ai/platform
    """

    name = "cerebras"
    tier = "free"
    default_model = "llama-3.3-70b"

    _base_url = "https://api.cerebras.ai/v1"

    def is_configured(self) -> bool:
        return bool(settings.cerebras_api_key)

    def complete(
        self,
        *,
        system: str,
        user: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> CompletionResult:
        chosen = model or self.default_model
        payload = {
            "model": chosen,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{self._base_url}/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {settings.cerebras_api_key}",
                    "Content-Type": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        text = data["choices"][0]["message"]["content"] or ""
        usage = data.get("usage", {}) or {}
        return CompletionResult(
            text=text,
            provider=self.name,
            model=chosen,
            tokens_in=int(usage.get("prompt_tokens", 0) or 0),
            tokens_out=int(usage.get("completion_tokens", 0) or 0),
        )
