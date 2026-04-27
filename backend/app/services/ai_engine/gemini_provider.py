from __future__ import annotations

from app.core.config import settings
from app.services.ai_engine.base import AIProvider, CompletionResult


class GeminiProvider(AIProvider):
    """Google Gemini — has a generous free tier (Gemini Flash)."""

    name = "gemini"
    tier = "free"
    default_model = "gemini-1.5-flash"

    def is_configured(self) -> bool:
        return bool(settings.gemini_api_key)

    def complete(
        self,
        *,
        system: str,
        user: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> CompletionResult:
        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)
        chosen = model or self.default_model
        gen_model = genai.GenerativeModel(
            model_name=chosen,
            system_instruction=system,
            generation_config={
                "max_output_tokens": max_tokens,
                "temperature": temperature,
            },
        )
        response = gen_model.generate_content(user)
        text = (response.text or "") if hasattr(response, "text") else ""
        return CompletionResult(text=text, provider=self.name, model=chosen)
